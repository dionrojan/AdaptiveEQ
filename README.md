# AdaptiveEQ

A Linux application that detects the currently playing song and automatically adapts equalizer settings to match it.

## Roadmap

- [x] **Phase 1:** Event-driven Now Playing listener (`playerctl --follow` / MPRIS)
- [ ] **Phase 2:** Online genre lookup (MusicBrainz / Last.fm) + SQLite cache
- [ ] **Phase 3:** EQ backend integration (EasyEffects / PipeWire) with smooth preset switching
- [ ] **Phase 4:** User overrides & UI (manual tweak persistence)
- [ ] **Phase 5:** Offline AI/DSP audio analysis (MFCC / spectral features / ONNX)
- [ ] *(Optional)* Rewrite core daemon in Rust for tiny footprint & native DSP

## Requirements

- Python 3.10+
- `playerctl` (MPRIS/D-Bus media controller)
- *(Later)* `easyeffects` or PipeWire (`pw-cli`)

## Quick Start

```bash
python3 -m adaptive_eq.main
```

Play any song in Spotify, VLC, MPV, or a browser tab and watch track metadata appear in the terminal.
