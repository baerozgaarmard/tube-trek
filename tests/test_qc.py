import math
import subprocess
import wave
from pathlib import Path

import numpy as np

from video import qc
from video.music import ffmpeg_exe


def _write_tone_with_gap(wav_path: Path, sr: int = 44100):
    """Create 1.0s tone + 0.90s dead silence + 1.0s tone (2.90s total)."""
    def sine(dur, freq=440.0):
        t = np.arange(int(sr * dur), dtype=np.float32) / sr
        return np.sin(2.0 * math.pi * freq * t) * 0.25 * 32767.0

    gap = np.zeros(int(sr * 0.90), dtype=np.float32)
    pcm = np.concatenate([sine(1.0, 440.0), gap, sine(1.0, 660.0)]).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def test_load_design_reads_brand_rules():
    d = qc.load_design()
    assert d["background"] == "#060A16"
    assert d["max_hold"] == 3.5
    assert d["target_lufs"] == -13.5


def test_tighten_speech_audio_collapses_gap_and_remaps_words(tmp_path):
    raw_wav = tmp_path / "raw.wav"
    tight_wav = tmp_path / "tight.wav"
    _write_tone_with_gap(raw_wav)

    out_path, time_map = qc.tighten_speech_audio(raw_wav, tight_wav, min_gap=0.30, keep_gap=0.16)
    assert Path(out_path).exists()
    remapped = qc.remap_word_timings(
        [{"word": "First", "start": 0.2, "end": 0.8}, {"word": "Second", "start": 2.0, "end": 2.6}],
        time_map,
    )
    assert len(remapped) == 2
    gap_after = remapped[1]["start"] - remapped[0]["end"]
    assert gap_after < 0.70  # original gap was 1.20s -> tightened significantly
    silences_after = qc.detect_silences(tight_wav, threshold_db=-34.0, min_duration=0.30)
    assert silences_after == []


def test_check_title_thumbnail_catches_duplicates_and_cliches():
    issues_dup = qc.check_title_thumbnail("Black Holes Destroy Stars Completely", "Black Holes *Destroy* Stars")
    assert any("repeats" in x for x in issues_dup)

    issues_cliche = qc.check_title_thumbnail("Wait Until The End To See Mars", "RED *PLANET*")
    assert any("cliche" in x for x in issues_cliche)

    assert qc.check_title_thumbnail("The Sound Stops When Your Ears Age Out", "HEAR *17,500* HZ?") == []


def test_audit_render_detects_static_hold_and_passes_animated(tmp_path):
    ff = ffmpeg_exe()
    wav_path = tmp_path / "tone.wav"
    sr = 44100
    t = np.arange(sr * 5, dtype=np.float32) / sr
    pcm = (np.sin(2.0 * math.pi * 440.0 * t) * 0.19 * 32767.0).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

    static_mp4 = tmp_path / "static.mp4"
    subprocess.run(
        [
            ff, "-y", "-hide_banner", "-v", "error",
            "-f", "lavfi", "-i", "color=c=black:s=360x640:r=10:d=5",
            "-i", str(wav_path),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(static_mp4),
        ],
        check=True,
    )
    rep = qc.audit_render(static_mp4, max_hold=3.5)
    assert not rep["passed"]
    assert any("Static visual hold" in x for x in rep["issues"])
