never edit the top-level readme unless explicitly asked to do so
organise individual experiments in /experiments, including simulator code, write-ups, generated worlds, and logs. general harness work stays in simbench/ and sandbox/
save compact agent-message-only transcripts (e.g. `*_transcripts.md`) in the repo for every experiment run by default, while keeping heavy raw JSONL session/tool dumps outside git (e.g. under `~/.local/share/simbench/`)
