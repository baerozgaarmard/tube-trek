# Audio Loudness Fix: Shared `-13.5 LUFS` Two-Pass Normalization (Dec 04, 2026)

- **Date**: 2026-12-04 (18:12 IST)
- **Trigger**: User reported output audio volume was *"very low"*. Direct `ffmpeg ebur128` audit revealed **all** pipeline renders (`microscopic_black_hole_in_your_room` at `-20.7 LUFS`, `recovery_01_dipole_repeller_push` at `-20.9 LUFS`, `viral_01_eye_illusion` initial render at `-19.8 LUFS` / `-5.3 dBFS` peak) were sitting ~6–7 dB quieter than YouTube Shorts' `-14 LUFS` ceiling.
- **Decision & Implementation**:
  1. Added `ffmpeg_exe()` + two-pass EBU R128 `normalize_loudness(audio_path, target_lufs=-13.5, true_peak=-1.0)` inside [video/music.py](../../video/music.py) so every exit path of `mix_music_with_narration` (`SFX-only`, `narration-only`, and `narration + music + SFX`) outputs normalized `-13.5 LUFS / -1 dBTP` audio cleanly.
  2. Wired [build_viral_short.py](../../build_viral_short.py) to use `music.normalize_loudness` and `music.ffmpeg_exe()` (removing duplicate FFmpeg discovery).
  3. Re-normalized `output/viral_01_eye_illusion/mixed_audio.wav` and stream-remuxed `output/viral_01_eye_illusion/final_short.mp4` (`-19.8 → -13.5 LUFS`, Peak `-0.9 dBFS`). Left already-published `2s-C54pyBuo` live untouched (already up to `76` views in ~15 min).
  4. Added `test_normalize_loudness_boosts_quiet_wav` in [tests/test_sfx.py](../../tests/test_sfx.py).
- **Files Modified**: `video/music.py`, `build_viral_short.py`, `tests/test_sfx.py`, `docs/conversations/conversation-2026-12-04-loudness-fix.md`.
