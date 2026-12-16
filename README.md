# AdaptiveEQ

A Linux application that detects the currently playing song and automatically adapts equalizer settings via EasyEffects / PipeWire.

## Roadmap

- [x] **Phase 1:** Event-driven Now Playing listener (`playerctl --follow` / MPRIS)
- [x] **Phase 2:** Online genre lookup (iTunes Search API) + SQLite cache & stats
- [x] **Phase 3:** EQ backend integration (`easyeffects` 10-band presets + genre mapping)
- [x] **Phase 4:** Per-song EQ overrides & connected local Web UI (`http://127.0.0.1:8765`)
- [ ] **Phase 5:** Offline AI/DSP audio analysis (MFCC / spectral features / ONNX)
- [ ] *(Optional)* Native desktop UI redesign / Rust daemon

## Requirements

- Python 3.10+ (pure standard library — no `pip install` needed yet)
- `playerctl` (MPRIS/D-Bus media controller)
- `easyeffects` (PipeWire audio effects engine)

## Quick Start

```bash
# Start listener + EasyEffects service + Web UI (opens browser automatically)
python3 -m adaptive_eq.main

# Or without opening a browser / in terminal-only mode:
python3 -m adaptive_eq.main --no-browser
python3 -m adaptive_eq.main --headless

# View cached listening stats in terminal:
python3 -m adaptive_eq.stats
```
