# TTS Lab Notes

Last updated: 2026-04-28 21:32 CST

## Goal

Explore zero-shot / prompt-conditioned TTS and voice conversion ideas without
touching shared system state on the lab server. The current baseline is a
private CosyVoice deployment on `gpu2-server`, now switched to
Fun-CosyVoice3-0.5B.

## Server Deployment

- Host: `gpu2-server`
- Private workspace: `/home/yanglh/L/tts_lab`
- CosyVoice repo: `/home/yanglh/L/tts_lab/CosyVoice`
- Conda env: `/home/yanglh/L/tts_lab/.env`
- Current WebUI URL on server: `http://127.0.0.1:50000`
- Access from local machine:

```bash
ssh -N -L 50000:127.0.0.1:50000 gpu2-server
```

Then open:

```text
http://127.0.0.1:50000
```

## Current Start / Stop Commands

```bash
ssh gpu2-server /home/yanglh/L/tts_lab/start_cosyvoice_webui.sh
ssh gpu2-server /home/yanglh/L/tts_lab/stop_cosyvoice_webui.sh
```

The start script binds to `127.0.0.1` by default and sets:

- `GRADIO_ANALYTICS_ENABLED=False`
- `HF_HUB_DISABLE_TELEMETRY=1`
- `CUDA_VISIBLE_DEVICES=0`

This keeps the WebUI local to the server unless accessed via SSH tunnel.

## CentOS 7 Compatibility Notes

The server is old bare-metal Linux:

- glibc: `2.17`
- system GCC: `4.8.5`
- GPU: RTX 4090 class CUDA machine

Main constraints:

- Avoid global/system changes.
- Avoid packages that force local C/C++ builds.
- Prefer binary wheels and user-space conda envs.
- Avoid `bitsandbytes` on this bare-metal glibc unless using a newer container/userland.

Private CosyVoice compatibility decisions:

- Use `torch==2.3.1+cu121`.
- Use `onnxruntime-gpu==1.16.3`, because newer ORT GPU wheels were not suitable here.
- Keep `pyarrow==18.1.0`; newer `pyarrow` can pull NumPy 2.x source builds.
- Omit `pyworld` from inference env; `cosyvoice/dataset/processor.py` was patched to import it lazily inside `compute_f0()`.
- Omit `deepspeed`, TensorRT packages, and other training/export extras for now.
- `webui.py` was patched to accept `--host` and to set audio output `streaming=False`, avoiding a runtime `ffprobe` dependency.

## Baseline Model: CosyVoice-300M

Model path:

```text
/home/yanglh/L/tts_lab/CosyVoice/pretrained_models/CosyVoice-300M
```

Confirmed working:

- CUDA visible in PyTorch.
- ONNXRuntime CUDA provider is available.
- `AutoModel(model_dir="pretrained_models/CosyVoice-300M")` loads.
- CLI zero-shot inference produced:

```text
/home/yanglh/L/tts_lab/cosyvoice_deploy_test.wav
```

Observed quality:

- WebUI works after disabling Gradio audio streaming.
- Zero-shot quality is usable but not exciting with the current prompt.
- Prompt quality probably matters a lot: use clean 8-15s speech, matching transcript,
  and the style/emotion you actually want transferred.

## Current Model: Fun-CosyVoice3-0.5B

Model:

```text
FunAudioLLM/Fun-CosyVoice3-0.5B-2512
```

Server path:

```text
/home/yanglh/L/tts_lab/CosyVoice/pretrained_models/Fun-CosyVoice3-0.5B
```

Download route:

- Hugging Face was unreachable from the server.
- ModelScope download worked on the lab network.

Confirmed working:

- `AutoModel(model_dir="pretrained_models/Fun-CosyVoice3-0.5B")` loads on GPU 0.
- PyTorch sees `NVIDIA GeForce RTX 4090`.
- CLI zero-shot inference produced:

```text
/home/yanglh/L/tts_lab/cosyvoice3_deploy_test.wav
```

Current restart shape:

```bash
ssh gpu2-server /home/yanglh/L/tts_lab/start_cosyvoice_webui.sh
```

The start script now defaults to:

```text
MODEL_DIR=pretrained_models/Fun-CosyVoice3-0.5B
```

If it fails, first check:

```bash
ssh gpu2-server 'tail -n 200 /home/yanglh/L/tts_lab/webui.log'
```

CosyVoice3-specific WebUI note:

- CosyVoice3 expects `<|endofprompt|>` in prompt/control text.
- `webui.py` was patched to auto-prefix `You are a helpful assistant.<|endofprompt|>` for CosyVoice3 zero-shot, cross-lingual, and instruct-style modes.
- Natural language control uses `inference_instruct2()` for CosyVoice2/3-style models and therefore needs a prompt audio clip.

## CosyVoice / CosyVoice3 Architecture Sketch

High-level pipeline:

1. Text frontend normalizes/tokenizes input text.
2. Prompt audio is encoded into speaker/style conditioning.
3. A speech tokenizer turns audio into discrete semantic/acoustic tokens.
4. An autoregressive LLM predicts speech tokens conditioned on text and prompt context.
5. A conditional flow-matching acoustic model converts token-level representations into acoustic features.
6. A HiFT-style neural vocoder reconstructs waveform audio.

Important pieces in the model directories:

- `campplus.onnx`: speaker embedding extractor.
- `speech_tokenizer*.onnx`: audio-to-token frontend.
- `llm.pt`: token-generation model.
- `flow.pt`: conditional flow-matching acoustic generator.
- `hift.pt`: waveform vocoder.
- `cosyvoice.yaml` / `cosyvoice3.yaml`: wiring/config for the components.

CosyVoice3 directionally changes the stack around:

- richer multilingual and in-the-wild training data,
- better speech tokenizer and token prediction,
- stronger post-training / instruction or preference-style optimization,
- better zero-shot robustness from short prompts,
- text-to-speech plus speech-to-speech style controllability.

## Tuning Ideas

Good first experiments before training:

- A/B prompt length: 3s vs 8s vs 15s.
- A/B prompt quality: dry close mic vs noisy/reference-character audio.
- A/B text style: neutral narration vs emotional dialogue vs short interjections.
- A/B model: `CosyVoice-300M` vs `Fun-CosyVoice3-0.5B`.

Potential self-tuning directions:

- Fine-tune only prompt/speaker adaptation pieces first, if the repo supports it cleanly.
- LoRA-style tuning on the LLM token generator is conceptually attractive but needs code support.
- Flow/vocoder tuning can change timbre and naturalness but is easier to destabilize.
- For "more fun" voice acting, speech-to-speech may preserve rhythm/emotion better than pure text-to-speech.

Useful references:

- CosyVoice repo: https://github.com/FunAudioLLM/CosyVoice
- Fun-CosyVoice3 model: https://huggingface.co/FunAudioLLM/Fun-CosyVoice3-0.5B-2512
- CosyVoice3 project page: https://funaudiollm.github.io/cosyvoice3/

## Fun-CosyVoice3-0.5B Config Snapshot

Observed from `pretrained_models/Fun-CosyVoice3-0.5B/cosyvoice3.yaml`:

- `sample_rate`: `24000`
- `token_frame_rate`: `25`
- `token_mel_ratio`: `2`
- `llm_input_size`: `896`
- `llm_output_size`: `896`
- `speech_token_size`: `6561`
- speaker embedding dim: `192`

Main modules:

- LLM: `cosyvoice.llm.llm.CosyVoice3LM`
- LLM backbone: `cosyvoice.llm.llm.Qwen2Encoder`
- Sampling: `cosyvoice.utils.common.ras_sampling`
- Flow: `cosyvoice.flow.flow.CausalMaskedDiffWithDiT`
- Flow decoder: `cosyvoice.flow.flow_matching.CausalConditionalCFM`
- Flow estimator: `cosyvoice.flow.DiT.dit.DiT`
- Vocoder: `cosyvoice.hifigan.generator.CausalHiFTGenerator`

Notable flow/DiT settings:

- mel dim: `80`
- DiT dim: `1024`
- DiT depth: `22`
- attention heads: `16`
- `pre_lookahead_len`: `3`
- CFM solver: `euler`
- CFM scheduler: `cosine`
- inference CFG rate: `0.7`

This means the most obvious hacking surfaces are:

- token sampling policy in `ras_sampling`,
- prompt/text frontend behavior,
- LLM token generation and conditioning,
- flow matching inference parameters,
- vocoder/f0 behavior,
- SFT or adapter experiments around the LLM and/or flow modules.
