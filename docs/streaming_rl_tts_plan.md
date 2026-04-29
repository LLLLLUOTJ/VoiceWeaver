# Streaming RL TTS Plan

Last updated: 2026-04-28 21:44 CST

## Direction

Build a streaming, continually improving TTS system on top of Fun-CosyVoice3.
The key idea is not just to fine-tune on a fixed dataset, but to keep accepting
new samples, generate audio continuously, score each generated segment, and
periodically update a lightweight policy without interrupting serving.

This is closer to online post-training than classic offline TTS fine-tuning.

## Why This Is Interesting

CosyVoice already has a GRPO example, but it is offline:

1. Prepare text samples.
2. Generate complete speech-token responses.
3. Convert tokens to waveform.
4. Run ASR and compute a reward.
5. Update the LLM with GRPO.

Our target is more dynamic:

1. New text/audio/user examples stream in.
2. The current policy emits speech token chunks.
3. Token chunks are converted to audio chunks with the streaming token2wav path.
4. Rewards arrive asynchronously from ASR, speaker similarity, quality proxies,
   latency, and optional user feedback.
5. A background trainer updates a small adapter.
6. A promoted adapter is hot-swapped only after a canary check.

## First Practical Scope

Do not train the whole CosyVoice3 stack first.

Start with:

- Frozen CosyVoice3 LLM, flow, and HiFT vocoder.
- Trainable LoRA or adapter on the LLM token generator.
- Frozen reference model for KL regularization.
- Small replay buffer with recent samples plus a stable anchor set.
- Background RL loop that writes candidate adapters to a private directory.
- Serving keeps using the last promoted adapter.

This reduces the chance of catastrophic drift.

## Policy, State, Action

Policy:

- CosyVoice3 LLM speech-token generator.

State:

- Text tokens.
- Prompt/control text with `<|endofprompt|>`.
- Prompt audio speech tokens.
- Speaker embedding.
- Previously emitted speech tokens.
- Optional stream/session metadata.

Action:

- Next speech token or a small chunk of speech tokens.

Environment:

- CosyVoice3 flow + HiFT converts speech tokens into audio.
- Reward services evaluate the audio and transcript.

## Reward Candidates

Content reward:

- ASR transcript vs target text.
- CER/WER or pinyin-level error rate for Chinese.

Speaker/style reward:

- CAM++/speaker embedding similarity between prompt and generated audio.
- Optional emotion/style classifier if we add one later.

Audio quality reward:

- No clipping.
- Reasonable RMS/loudness.
- VAD speech ratio.
- Anti-repetition and anti-silence penalties.
- MOS proxy if we can find a lightweight model that runs on the server.

Streaming reward:

- Time to first audio.
- Chunk real-time factor.
- Boundary smoothness between chunks.
- Penalize late chunks and repeated stalls.

Human reward:

- User thumbs up/down in WebUI.
- Pairwise A/B preference when comparing two adapter snapshots.

## Safer Training Loop

Use a shadow-training design:

1. Live server generates with `adapter_current`.
2. Requests and outputs are logged to a local private queue.
3. Reward workers score outputs asynchronously.
4. Trainer updates `adapter_candidate`.
5. Candidate runs a canary eval on fixed prompts.
6. If it passes, promote candidate to `adapter_current`.
7. Keep rollback to the previous adapter.

Avoid direct online updates to the live weights.

## Minimal Prototype

Milestone 1:

- Build a sample queue format for text, prompt audio, prompt transcript, generated
  tokens/audio path, and reward fields.
- Add an offline scorer that runs content reward and basic audio reward.
- Reuse the existing CosyVoice GRPO reward shape as inspiration.

Milestone 2:

- Capture speech tokens during streaming inference.
- Add a small local replay buffer.
- Generate N candidates per prompt with different sampling seeds.
- Rank candidates by reward.

Milestone 3:

- Convert CosyVoice3 LLM to a Hugging Face-compatible training form if needed.
- Add LoRA/adapter training rather than full fine-tuning.
- Train on pairwise/ranked samples first, then try GRPO.

Milestone 4:

- Add WebUI preference collection and adapter promotion/rollback.

## Biggest Risks

- Reward hacking: ASR reward alone may make speech clearer but less natural.
- Latency/quality tradeoff: optimizing streaming speed can hurt prosody.
- Catastrophic voice drift: online feedback can destroy speaker similarity.
- Infrastructure weight: official GRPO recipe expects veRL/vLLM/Triton-style
  components, which may be too heavy for the current CentOS 7 setup.

## Current Recommendation

Prototype the data/reward/stream logging loop first, then decide whether to use
veRL GRPO, DPO-style ranked fine-tuning, or a smaller custom REINFORCE/GRPO loop.
For this server, a lightweight adapter loop is more realistic than reproducing
the full official GRPO stack immediately.
