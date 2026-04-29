# Commit Rules

Last updated: 2026-04-29

## Source of Truth

Use the local checkout as the Git source of truth:

```text
/Users/lintianjian/VoiceWeaver
```

Use the lab server only for experiments, model downloads, runtime checks, and
temporary generated artifacts:

```text
/home/yanglh/L/tts_lab
/home/yanglh/L/VoiceWeaver
```

## Commit / Push Policy

- Commit and push from the local machine, not from the lab server.
- Keep Git author identity local: `llllluo <lintj5@mail2.sysu.edu.cn>`.
- If files are created or edited on the server, sync only the lightweight files
  back to the local checkout before committing.
- Do not configure GitHub SSH keys or global Git identity on shared lab servers.
- Do not treat the server as the only copy of important code or notes.

## What Belongs In Git

- Reproducible scripts.
- Small deployment helpers.
- Compatibility requirements files.
- Patch files for upstream repos.
- Design notes, experiment notes, and rebuild instructions.
- Tiny sample manifests if they do not contain sensitive or copyrighted payloads.

## What Must Stay Out Of Git

- Conda or virtual environments.
- Model weights and downloaded pretrained models.
- Generated audio/video.
- Large datasets or scraped payloads.
- Runtime logs, PID files, caches, checkpoints, and experiment outputs.
- Server-specific secrets, tokens, SSH keys, or private paths beyond documented
  rebuild examples.

## Recommended Flow

1. Run experiments on the server.
2. Export only patches, scripts, manifests, and notes.
3. Sync those lightweight files to `/Users/lintianjian/VoiceWeaver`.
4. Review `git status` and `git diff` locally.
5. Commit locally.
6. Push locally.

If the server disappears, the GitHub repo plus this local checkout should be
enough to reconstruct the setup on a new machine.
