# AdaptiveEQ

A Linux application that detects the currently playing song and automatically adapts equalizer settings via EasyEffects / PipeWire.

## Roadmap

- [x] **Phase 1:** Event-driven Now Playing listener (`playerctl --follow` / MPRIS)
- [x] **Phase 2:** Online genre lookup (iTunes Search API) + SQLite cache & stats
- [x] **Phase 3:** EQ backend integration (`easyeffects` 10-band presets + genre mapping)
- [x] **Phase 4:** Per-song EQ overrides & native PySide6 (Qt 6 / KDE) desktop UI
- [ ] **Phase 5:** Offline AI/DSP audio analysis (MFCC / spectral features / ONNX)
- [ ] *(Optional)* FigCraft UI redesign / Rust daemon

## Requirements

- Python 3.10+
- `PySide6` (Qt 6 desktop UI + KDE system tray support)
- `playerctl` (MPRIS/D-Bus media controller)
- `easyeffects` (PipeWire audio effects engine)

## Quick Start

```bash
# Launch the native Qt / KDE desktop app:
python3 -m adaptive_eq.main

# Or run in terminal-only mode:
python3 -m adaptive_eq.main --headless

# View cached listening stats in terminal:
python3 -m adaptive_eq.stats
```
