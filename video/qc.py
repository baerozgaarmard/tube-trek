"""
Post-render QC & speech-tightening helpers (ytb-edit-kit + brand/design.json).
Runs cleanly via bundled ffmpeg + NumPy with optional faster-whisper enhancement.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

from video.music import ffmpeg_exe

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DESIGN = {
    "background": "#060A16",
    "text": "#FFFFFF",
    "accent": "#FFD60A",
    "accent_2": "#38E8FF",
    "max_hold": 3.5,
    "target_lufs": -13.5,
    "true_peak_dbtp": -1.0,
}
_CLICHE_PATTERNS = (
    "you won't believe",
    "mind blowing facts",
    "wait until the end",
    "shocking truth",
)


def load_design(design_path: str | Path | None = None) -> dict:
    """Load brand/design.json merged with safe defaults."""
    out = dict(DEFAULT_DESIGN)
    path = Path(design_path) if design_path else (ROOT_DIR / "brand" / "design.json")
    if path.exists():
        try:
            out.update(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            pass
    return out


def probe_duration(media_path: str | Path) -> float:
    """Return media duration in seconds via ffmpeg stream probe."""
    res = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-i", str(media_path)],
        capture_output=True, text=True,
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
    if not m:
        return 0.0
    h, mins, secs = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return round(h * 3600 + mins * 60 + secs, 4)


def detect_silences(
    media_path: str | Path,
    threshold_db: float = -34.0,
    min_duration: float = 0.30,
) -> list[dict]:
    """Detect silent spans via ffmpeg silencedetect."""
    dur = probe_duration(media_path)
    res = subprocess.run(
        [
            ffmpeg_exe(), "-hide_banner", "-i", str(media_path),
            "-af", f"silencedetect=n={threshold_db}dB:d={min_duration}",
            "-f", "null", "-",
        ],
        capture_output=True, text=True,
    )
    spans: list[dict] = []
    cur_start: float | None = None
    for line in (res.stderr or "").splitlines():
        ms = re.search(r"silence_start:\s*([-+]?\d*\.?\d+)", line)
        if ms:
            cur_start = max(0.0, float(ms.group(1)))
            continue
        me = re.search(r"silence_end:\s*([-+]?\d*\.?\d+)\s*\|\s*silence_duration:\s*([-+]?\d*\.?\d+)", line)
        if me:
            end = float(me.group(1))
            sdur = float(me.group(2))
            start = cur_start if cur_start is not None else max(0.0, end - sdur)
            spans.append({"start": round(start, 3), "end": round(end, 3), "duration": round(sdur, 3)})
            cur_start = None
    if cur_start is not None and dur > cur_start + min_duration:
        spans.append({
            "start": round(cur_start, 3),
            "end": round(dur, 3),
            "duration": round(dur - cur_start, 3),
        })
    return spans


def _map_orig_time(t_orig: float, time_map: list[dict]) -> float:
    if not time_map:
        return t_orig
    for seg in time_map:
        if t_orig <= seg["orig_start"]:
            return seg["new_start"]
        if seg["orig_start"] <= t_orig <= seg["orig_end"]:
            return seg["new_start"] + (t_orig - seg["orig_start"])
    return time_map[-1]["new_end"]


def remap_word_timings(
    words: list[dict],
    time_map: list[dict],
    offset_s: float = 0.0,
) -> list[dict]:
    """Remap word timestamps from original speech audio onto tightened timeline."""
    out: list[dict] = []
    prev_end = offset_s
    for w in words:
        ns = round(offset_s + _map_orig_time(float(w["start"]), time_map), 3)
        ne = round(offset_s + _map_orig_time(float(w["end"]), time_map), 3)
        ns = max(offset_s, ns)
        ne = max(ns + 0.04, ne)
        if ns < prev_end - 0.02:
            ns = prev_end
            ne = max(ns + 0.04, ne)
        prev_end = ne
        out.append({"word": w["word"], "start": ns, "end": ne})
    return out


def tighten_speech_audio(
    src_path: str | Path,
    out_wav: str | Path | None = None,
    min_gap: float = 0.30,
    keep_gap: float = 0.16,
    lead_in: float = 0.02,
    tail_out: float = 0.06,
    fade_ms: float = 12.0,
    threshold_db: float = -34.0,
) -> tuple[str, list[dict]]:
    """
    Collapse dead speech silences > min_gap down to keep_gap with click-free crossfades.
    Returns (out_wav_path, time_map) so word captions can be remapped identically.
    """
    src = Path(src_path)
    out = Path(out_wav) if out_wav else src.with_suffix(".tight.wav")
    ff = ffmpeg_exe()

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        decoded = Path(tf.name)
    try:
        subprocess.run(
            [ff, "-y", "-hide_banner", "-v", "error", "-i", str(src), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(decoded)],
            check=True, capture_output=True, text=True,
        )
        with wave.open(str(decoded), "rb") as wf:
            sr = wf.getframerate()
            pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32)

        dur = len(pcm) / float(sr)
        silences = detect_silences(decoded, threshold_db=threshold_db, min_duration=min_gap)

        # Convert silence spans into kept speech windows
        kept: list[tuple[float, float]] = []
        cursor = 0.0
        half_keep = max(0.0, keep_gap / 2.0)
        for sp in silences:
            s, e = sp["start"], sp["end"]
            if s <= 0.03:
                # Leading pause before first word
                cut_to = max(cursor, e - lead_in)
                if cut_to > cursor:
                    cursor = cut_to
                continue
            if e >= dur - 0.03:
                # Trailing silence at end
                seg_end = min(dur, s + tail_out)
                if seg_end > cursor + 0.02:
                    kept.append((cursor, seg_end))
                cursor = dur
                break
            seg_end = min(dur, s + half_keep)
            if seg_end > cursor + 0.02:
                kept.append((cursor, seg_end))
            cursor = max(seg_end, e - half_keep)
        if cursor < dur - 0.02:
            kept.append((cursor, dur))
        if not kept:
            kept = [(0.0, dur)]

        fade_n = int(round(sr * (fade_ms / 1000.0)))
        pieces: list[np.ndarray] = []
        time_map: list[dict] = []
        new_cursor = 0.0
        for idx, (s, e) in enumerate(kept):
            i0 = max(0, min(len(pcm), int(round(s * sr))))
            i1 = max(i0 + 1, min(len(pcm), int(round(e * sr))))
            chunk = pcm[i0:i1].copy()
            fn = min(fade_n, len(chunk) // 4)
            if fn > 1:
                ramp = np.linspace(0.0, 1.0, fn, dtype=np.float32)
                if idx > 0:
                    chunk[:fn] *= ramp
                if idx < len(kept) - 1:
                    chunk[-fn:] *= (1.0 - ramp)
            pieces.append(chunk)
            seg_len = len(chunk) / float(sr)
            time_map.append({
                "orig_start": round(i0 / float(sr), 4),
                "orig_end": round(i1 / float(sr), 4),
                "new_start": round(new_cursor, 4),
                "new_end": round(new_cursor + seg_len, 4),
            })
            new_cursor += seg_len

        merged = np.clip(np.concatenate(pieces), -32768, 32767).astype(np.int16)
        out.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(merged.tobytes())
        return str(out), time_map
    finally:
        if decoded.exists():
            os.unlink(decoded)


def measure_loudness(media_path: str | Path) -> dict:
    """Measure integrated LUFS, LRA, and Peak dBFS using ffmpeg ebur128."""
    res = subprocess.run(
        [
            ffmpeg_exe(), "-hide_banner", "-i", str(media_path),
            "-af", "ebur128=peak=true", "-f", "null", "-",
        ],
        capture_output=True, text=True,
    )
    txt = res.stderr or ""
    idx = txt.rfind("Summary:")
    tail = txt[idx:] if idx >= 0 else txt
    m_i = re.search(r"I:\s*([-+]?\d*\.?\d+)\s*LUFS", tail)
    m_lra = re.search(r"LRA:\s*([-+]?\d*\.?\d+)\s*LU", tail)
    m_pk = re.search(r"Peak:\s*([-+]?\d*\.?\d+)\s*dBFS", tail)
    return {
        "integrated_lufs": float(m_i.group(1)) if m_i else None,
        "lra_lu": float(m_lra.group(1)) if m_lra else None,
        "true_peak_dbtp": float(m_pk.group(1)) if m_pk else None,
    }


def detect_visual_motion(
    mp4_path: str | Path,
    sample_fps: float = 2.0,
    diff_threshold: float = 0.65,
    cut_threshold: float = 12.0,
) -> dict:
    """
    Sample lightweight 90x160 RGB frames at sample_fps and compute:
      - max_static_hold_s: longest stretch where consecutive frame diff < diff_threshold
      - scene_cuts: timestamps where mean pixel change >= cut_threshold
      - mean_motion: average pixel delta across active video
    """
    proc = subprocess.run(
        [
            ffmpeg_exe(), "-hide_banner", "-v", "error", "-i", str(mp4_path),
            "-vf", f"fps={sample_fps},scale=90:160",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ],
        capture_output=True,
    )
    if proc.returncode != 0 or not proc.stdout:
        return {"frames": 0, "max_static_hold_s": 0.0, "scene_cuts": [], "mean_motion": 0.0}

    frame_bytes = 90 * 160 * 3
    n = len(proc.stdout) // frame_bytes
    if n < 2:
        return {"frames": n, "max_static_hold_s": round(n / sample_fps, 2), "scene_cuts": [], "mean_motion": 0.0}

    arr = np.frombuffer(proc.stdout[: n * frame_bytes], dtype=np.uint8).reshape((n, 90 * 160 * 3)).astype(np.float32)
    diffs = np.mean(np.abs(arr[1:] - arr[:-1]), axis=1)

    dt = 1.0 / sample_fps
    static_run = 0
    max_run = 0
    scene_cuts: list[float] = []
    for i, d in enumerate(diffs):
        if d >= cut_threshold:
            scene_cuts.append(round((i + 1) * dt, 2))
        if d < diff_threshold:
            static_run += 1
            if static_run > max_run:
                max_run = static_run
        else:
            static_run = 0

    return {
        "frames": n,
        "max_static_hold_s": round((max_run + 1) * dt, 2),
        "scene_cuts": scene_cuts,
        "mean_motion": round(float(diffs.mean()), 3),
    }


def check_title_thumbnail(title: str | None, thumb_text: str | None) -> list[str]:
    """Validate title + thumbnail pair against YouTube packaging best practices."""
    issues: list[str] = []
    if title:
        low_t = title.lower()
        for pat in _CLICHE_PATTERNS:
            if pat in low_t:
                issues.append(f"Title uses worn-out cliche phrase '{pat}'")
    if thumb_text is not None:
        clean_words = [w.strip("*.,!?…:").lower() for w in thumb_text.split() if w.strip("*.,!?…:")]
        if not clean_words:
            issues.append("Thumbnail text is empty")
        elif len(clean_words) > 5:
            issues.append(f"Thumbnail text too long ({len(clean_words)} words > 5)")
        if title:
            t_words = {
                w.strip("*.,!?…:#").lower()
                for w in title.split()
                if len(w.strip("*.,!?…:#")) >= 3
            }
            th_set = {w for w in clean_words if len(w) >= 3}
            if t_words and th_set and (len(th_set & t_words) / len(th_set)) >= 0.75:
                issues.append("Thumbnail repeats the video title instead of adding a curiosity angle")
    return issues


def _overlaps_any(s: dict, windows: list[tuple[float, float]]) -> bool:
    return any(s["start"] < w_end and s["end"] > w_start for w_start, w_end in windows)


def audit_render(
    mp4_path: str | Path,
    title: str | None = None,
    thumb_text: str | None = None,
    max_silence: float = 0.35,
    max_hold: float | None = None,
    lufs_range: tuple[float, float] = (-15.0, -12.0),
    max_peak_dbtp: float = -0.5,
    sample_fps: float = 2.0,
    diff_threshold: float = 0.65,
    ignore_silence_windows: list[tuple[float, float]] | None = None,
) -> dict:
    """Run full pre-upload QC gate on rendered MP4 against brand/design.json + ytb-edit-kit standards."""
    design = load_design()
    hold_limit = float(design.get("max_hold", 3.5)) if max_hold is None else float(max_hold)
    issues: list[str] = []
    warnings: list[str] = []

    mp4 = Path(mp4_path)
    if not mp4.exists():
        return {"passed": False, "issues": [f"Missing render: {mp4}"], "warnings": []}

    dur = probe_duration(mp4)
    loud = measure_loudness(mp4)
    lufs = loud["integrated_lufs"]
    peak = loud["true_peak_dbtp"]
    if lufs is None or not (lufs_range[0] <= lufs <= lufs_range[1]):
        issues.append(f"Integrated loudness {lufs} LUFS outside [{lufs_range[0]}, {lufs_range[1]}]")
    if peak is None or peak > max_peak_dbtp:
        issues.append(f"True peak {peak} dBFS exceeds {max_peak_dbtp} dBFS")

    silences = detect_silences(mp4, threshold_db=-34.0, min_duration=max_silence)
    if ignore_silence_windows:
        silences = [s for s in silences if not _overlaps_any(s, ignore_silence_windows)]
    for s in silences:
        # Ignore sub-0.40s tiny tail at the very last frame of AAC muxing
        if s["end"] >= dur - 0.12 and s["duration"] <= 0.42:
            continue
        issues.append(f"Dead silence {s['start']:.2f}s..{s['end']:.2f}s ({s['duration']:.2f}s > {max_silence}s)")

    motion = detect_visual_motion(mp4, sample_fps=sample_fps, diff_threshold=diff_threshold)
    if motion["max_static_hold_s"] > hold_limit:
        issues.append(
            f"Static visual hold {motion['max_static_hold_s']:.2f}s exceeds max_hold {hold_limit:.2f}s"
        )

    issues.extend(check_title_thumbnail(title, thumb_text))

    # Optional faster-whisper intelligibility spot check (skipped cleanly if unavailable/DLL missing)
    transcript_words = None
    try:
        from faster_whisper import WhisperModel  # type: ignore
        model = WhisperModel("tiny.en", device="cpu", compute_type="int8")
        segs, _ = model.transcribe(str(mp4), word_timestamps=False)
        transcript_words = sum(len(seg.text.split()) for seg in segs)
    except Exception as exc:
        warnings.append(f"faster-whisper check skipped: {type(exc).__name__}")

    return {
        "passed": len(issues) == 0,
        "file": str(mp4),
        "duration": dur,
        "lufs": lufs,
        "true_peak_dbtp": peak,
        "silences": silences,
        "scene_cuts": motion["scene_cuts"],
        "max_static_hold_s": motion["max_static_hold_s"],
        "mean_motion": motion["mean_motion"],
        "transcript_words": transcript_words,
        "issues": issues,
        "warnings": warnings,
    }
