import json
import os
import re
import subprocess
import wave
import numpy as np
from video import music, sfx


def test_generate_whoosh(tmp_path):
    out = str(tmp_path / "whoosh.wav")
    path = sfx.generate_whoosh(out, duration=0.1)
    assert os.path.exists(path)
    with wave.open(path, "rb") as f:
        assert f.getnchannels() == 1
        assert f.getframerate() == 44100
        assert f.getnframes() > 0


def test_generate_pop(tmp_path):
    out = str(tmp_path / "pop.wav")
    path = sfx.generate_pop(out, duration=0.05)
    assert os.path.exists(path)
    with wave.open(path, "rb") as f:
        assert f.getnchannels() == 1
        assert f.getframerate() == 44100
        assert f.getnframes() > 0


def test_generate_sub_drop(tmp_path):
    out = str(tmp_path / "sub_drop.wav")
    path = sfx.generate_sub_drop(out, duration=0.2)
    assert os.path.exists(path)
    with wave.open(path, "rb") as f:
        assert f.getnchannels() == 1
        assert f.getframerate() == 44100
        assert f.getnframes() > 0


def test_generate_mechanical_click(tmp_path):
    out = str(tmp_path / "click.wav")
    path = sfx.generate_mechanical_click(out, duration=0.04)
    assert os.path.exists(path)
    with wave.open(path, "rb") as f:
        assert f.getnchannels() == 1
        assert f.getframerate() == 44100
        assert f.getnframes() > 0


def test_generate_cinematic_braam(tmp_path):
    out = str(tmp_path / "braam.wav")
    path = sfx.generate_cinematic_braam(out, duration=0.2)
    assert os.path.exists(path)
    with wave.open(path, "rb") as f:
        assert f.getnchannels() == 1
        assert f.getframerate() == 44100
        assert f.getnframes() > 0


def test_normalize_loudness_boosts_quiet_wav(tmp_path):
    sr = 44100
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    sig = (np.sin(2 * np.pi * 440 * t) * 0.05 * 32767).astype(np.int16)
    wav_path = str(tmp_path / "quiet.wav")
    with wave.open(wav_path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(sig.tobytes())

    music.normalize_loudness(wav_path, target_lufs=-13.5, true_peak=-1.0)
    res = subprocess.run(
        [music.ffmpeg_exe(), "-i", wav_path, "-af", "loudnorm=I=-13.5:TP=-1.0:LRA=7:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    stats = json.loads(re.search(r"\{[\s\S]*?\"input_i\"[\s\S]*?\}", res.stderr).group(0))
    assert -14.5 <= float(stats["input_i"]) <= -12.5
    assert float(stats["input_tp"]) <= -0.8
