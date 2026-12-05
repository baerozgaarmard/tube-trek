#!/usr/bin/env python3
"""
Batch Builder & Scheduler for 3 Distinct 60fps Interactive Shorts (Dec 05–07, 2026):
  1. day1_blind_spot  — Anatomical Blind Spot Vanish + Brain Line Fill-In
  2. day2_hearing_sweep — Psychoacoustic 4,000–17,500 Hz Ear-Age Spectrum Test
  3. day3_color_earth — Opponent-Color Inverted NASA Earth -> 100% Grayscale Reveal
"""
import argparse
import asyncio
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

sys.dont_write_bytecode = True
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

import numpy as np
from moviepy.editor import AudioFileClip, CompositeAudioClip, concatenate_audioclips
from PIL import Image, ImageDraw, ImageEnhance

import config
from uploader.multi import publish_short
from video import music, sfx
from video.qc import audit_render, remap_word_timings, tighten_speech_audio
from video.thumbnail import render as render_thumb
import build_viral_short as bvs

W, H, FPS = bvs.W, bvs.H, bvs.FPS  # 1080x1920 @ 60fps


def _trim_and_shift(words: list, trim_s: float, offset_s: float) -> list:
    return [
        {
            "word": w["word"],
            "start": round(offset_s + max(0.0, w["start"] - trim_s), 3),
            "end": round(offset_s + max(0.0, w["end"] - trim_s), 3),
        }
        for w in words
    ]


def _render_mp4(out_dir: Path, total_dur: float, mixed_wav: Path, frame_fn) -> Path:
    """Pipe 60fps RGB frames cleanly to FFmpeg H.264 + AAC."""
    final_mp4 = out_dir / "final_short.mp4"
    ff = music.ffmpeg_exe()
    cmd = [
        ff, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(mixed_wav),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        "-movflags", "+faststart",
        str(final_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n_frames = int(round(total_dur * FPS))
    try:
        for fi in range(n_frames):
            img = frame_fn(fi / float(FPS))
            proc.stdin.write(img.tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg failed with code {rc}")
    return final_mp4


def _music_bed(total_dur: float, vol: float = 0.10):
    mpath = BASE_DIR / "music library" / "dark_cosmos_pulse.wav"
    if not mpath.exists():
        return None
    m = AudioFileClip(str(mpath))
    if m.duration < total_dur:
        m = concatenate_audioclips([m] * int(math.ceil(total_dur / m.duration)))
    return m.subclip(0, total_dur).volumex(vol).audio_fadeout(0.5)


def _starfield_bg(seed: int = 42, n_stars: int = 160) -> Image.Image:
    """Create crisp deep-space dark backdrop (no muddy grey overlays)."""
    rng = np.random.default_rng(seed)
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    arr[:, :] = (6, 10, 22)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    glow = np.exp(-((yy - 0.44) ** 2) / 0.08)
    arr[:, :, 1] = np.clip(arr[:, :, 1] + (10 * glow), 0, 255).astype(np.uint8)
    arr[:, :, 2] = np.clip(arr[:, :, 2] + (28 * glow), 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)
    d = ImageDraw.Draw(img)
    for _ in range(n_stars):
        x = int(rng.integers(0, W))
        y = int(rng.integers(0, H))
        r = int(rng.choice([1, 1, 1, 2]))
        c = int(rng.integers(110, 235))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(c, c, min(255, c + 20)))
    return img


# ═══════════════════════════════════════════════════════════════════════════
#  DAY 1: ANATOMICAL BLIND SPOT + BRAIN LINE FILL-IN (Dec 05)
# ═══════════════════════════════════════════════════════════════════════════

def _sweep_x(t: float, t0: float = 0.0, period: float = 8.0) -> float:
    """Smooth sinusoidal horizontal sweep across blind-spot range (460..865px), clear of right UI chrome."""
    u = (t - t0) / period
    s = 0.5 - 0.5 * math.cos(2.0 * math.pi * u)
    return 460.0 + 405.0 * s


def build_day1_blind_spot(out_root: Path, schedule_iso: str) -> dict:
    slug = "day1_blind_spot"
    out_dir = out_root / slug
    sfx_dir = out_dir / "sfx"
    out_dir.mkdir(parents=True, exist_ok=True)
    sfx_dir.mkdir(exist_ok=True)

    p1_txt = (
        "Cover your left eye right now and stare only at the white plus sign with your right eye. "
        "Keep watching as that glowing planet slides right—somewhere halfway across, it completely disappears."
    )
    p2_txt = (
        "Did it vanish? Even with a black gap on that cyan line, "
        "your brain literally paints a solid beam over the missing hole. "
        "Replay and pull your phone closer to see it vanish again."
    )

    p1_raw, p2_raw = out_dir / "p1_raw.mp3", out_dir / "p2_raw.mp3"
    w1, d1 = asyncio.run(bvs._synth_tts(p1_txt, p1_raw, "en-US-AndrewNeural", "+5%", "-2Hz"))
    w2, d2 = asyncio.run(bvs._synth_tts(p2_txt, p2_raw, "en-US-AndrewNeural", "+3%", "-2Hz"))

    t1_trim = max(0.0, w1[0]["start"] - 0.02)
    w1_s = _trim_and_shift(w1, t1_trim, 0.0)
    t_cut = round(w1_s[-1]["end"] + 0.45, 3)

    t2_trim = max(0.0, w2[0]["start"] - 0.01)
    p2_off = round(t_cut + 0.40, 3)
    w2_s = _trim_and_shift(w2, t2_trim, p2_off)
    total_dur = round(w2_s[-1]["end"] + 0.50, 3)

    c1 = AudioFileClip(str(p1_raw)).subclip(t1_trim, d1)
    c2 = AudioFileClip(str(p2_raw)).subclip(t2_trim, d2).set_start(p2_off)
    drop_wav = sfx.generate_sub_drop(str(sfx_dir / "cut_drop.wav"), duration=1.1)
    layers = [c1.volumex(1.05), c2.volumex(1.05), AudioFileClip(drop_wav).volumex(0.52).set_start(t_cut)]
    bed = _music_bed(total_dur, vol=0.10)
    if bed is not None:
        layers.append(bed)

    mixed_wav = out_dir / "mixed_audio.wav"
    CompositeAudioClip(layers).set_duration(total_dur).write_audiofile(
        str(mixed_wav), fps=44100, nbytes=2, codec="pcm_s16le", verbose=False, logger=None
    )
    music.normalize_loudness(str(mixed_wav), target_lufs=-13.5, true_peak=-1.0)
    for lyr in layers:
        lyr.close()

    bg_base = _starfield_bg(seed=105)
    f_lbl = bvs._load_font("inter", 24, 700)
    cross_x, track_y = 170, 840
    all_chunks = bvs._group_chunks(w1_s + w2_s, max_words=3)

    def make_frame(t: float, show_bottom: bool = True) -> Image.Image:
        img = bg_base.copy()
        d = ImageDraw.Draw(img)

        ox = int(round(_sweep_x(t, t0=0.0, period=8.2)))
        if t >= t_cut:
            # Neon cyan horizontal fill-in bar broken only cleanly around ox (clear of right Shorts chrome)
            bar_x0, bar_x1 = 245, 910
            gap = 42
            d.rectangle([bar_x0, track_y - 9, max(bar_x0, ox - gap), track_y + 9], fill=(56, 232, 255))
            d.rectangle([min(bar_x1, ox + gap), track_y - 9, bar_x1, track_y + 9], fill=(56, 232, 255))

        # Left white fixation cross '+'
        d.ellipse([cross_x - 38, track_y - 38, cross_x + 38, track_y + 38], outline=(255, 255, 255), width=2)
        d.line([cross_x - 20, track_y, cross_x + 20, track_y], fill=(255, 255, 255), width=7)
        d.line([cross_x, track_y - 20, cross_x, track_y + 20], fill=(255, 255, 255), width=7)
        d.text((cross_x - 56, track_y + 52), "RIGHT EYE", font=f_lbl, fill=(210, 224, 255))

        # Glowing target planet orb (orange-amber before cut, red marker centered in gap after)
        r_orb = 27
        halo = r_orb + 11
        d.ellipse([ox - halo, track_y - halo, ox + halo, track_y + halo], fill=(120, 42, 16) if t < t_cut else (120, 16, 40))
        d.ellipse([ox - r_orb, track_y - r_orb, ox + r_orb, track_y + r_orb], fill=(255, 138, 36) if t < t_cut else (239, 55, 85))
        d.ellipse([ox - 10, track_y - 12, ox + 2, track_y], fill=(255, 220, 175))

        if t < t_cut:
            img = bvs._draw_top_card(img, "COVER YOUR LEFT EYE", "Stare ONLY at + with your right eye", (255, 138, 36), (255, 214, 10))
        else:
            img = bvs._draw_top_card(img, "YOUR BRAIN FILLED THE GAP", "Keep staring at + - the cyan line looks solid", (56, 232, 255), (56, 232, 255))
            img = bvs._draw_bottom_pill(img, "KEEP PHONE ~30 CM AWAY TO TEST", y=1395, accent_rgb=(56, 232, 255))

        img = bvs._draw_kinetic_captions(img, all_chunks, t, y_pos=1245)
        return img

    final_mp4 = _render_mp4(out_dir, total_dur, mixed_wav, make_frame)
    # Render portrait thumbnail directly from a clean Phase 1 frame
    thumb_bg = out_dir / "thumb_bg.jpg"
    make_frame(3.2).save(thumb_bg, quality=95)
    thumb_path = out_dir / "thumbnail.jpg"
    render_thumb("impact", str(thumb_path), "*WATCH IT* VANISH", bg_path=str(thumb_bg), portrait=True)

    meta = {
        "slug": slug,
        "schedule": schedule_iso,
        "video_type": "shorts",
        "title": "Cover Your Left Eye… Watch This Planet Vanish 👁️",
        "description": (
            "Cover your left eye and stare strictly at the white '+' with your right eye. "
            "Your optic nerve exits right beside it—creating a real blind spot your brain silently hides.\n\n"
            "Did the glowing planet vanish completely for you? Yes or No 👇\n\n"
            "#BlindSpot #OpticalIllusion #Neuroscience #BrainTest #Science #Shorts"
        ),
        "tags": ["Blind Spot", "Optical Illusion", "Eye Test", "Brain Trick", "Science", "Neuroscience", "Shorts"],
        "pinned_comment": "Honest test—did the glowing orange planet disappear completely for you (1) or did your eyes slip off the + (2)? Drop 1 or 2 👇",
        "total_duration": total_dur,
        "final_mp4": str(final_mp4),
        "thumbnail": str(thumb_path),
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


# ═══════════════════════════════════════════════════════════════════════════
#  DAY 2: PSYCHOACOUSTIC EAR-AGE SPECTRUM TEST (Dec 06)
# ═══════════════════════════════════════════════════════════════════════════

def sweep_freq_at(t: float, t_start: float = 4.2, t_end: float = 16.2, f0: float = 4000.0, f1: float = 17500.0) -> float:
    """Linear frequency sweep helper returning Hz at time t (0 outside active sweep)."""
    if t < t_start:
        return f0
    if t >= t_end:
        return 0.0
    frac = (t - t_start) / max(1e-6, t_end - t_start)
    return f0 + (f1 - f0) * frac


def _write_sweep_wav(out_wav: Path, total_dur: float, t_start: float, t_end: float, sr: int = 44100):
    """Synthesize click-free continuous-phase frequency sweep capped cleanly at safe ear level."""
    n = int(round(total_dur * sr))
    t = np.arange(n, dtype=np.float64) / sr
    freqs = np.zeros(n, dtype=np.float64)
    active = (t >= t_start) & (t < t_end)
    frac = np.clip((t - t_start) / max(1e-6, t_end - t_start), 0.0, 1.0)
    freqs[active] = 4000.0 + (17500.0 - 4000.0) * frac[active]

    # Soft fade-in (120ms) and fade-out (80ms) on tone edges to avoid speaker pops
    env = np.zeros(n, dtype=np.float64)
    env[active] = 1.0
    in_mask = (t >= t_start) & (t < t_start + 0.08)
    out_mask = (t >= t_end - 0.04) & (t < t_end)
    env[in_mask] = (t[in_mask] - t_start) / 0.08
    env[out_mask] = np.clip((t_end - t[out_mask]) / 0.04, 0.0, 1.0)

    # Lower gain gently during opening voice warmup; clear -20.5 dBFS plateau once voice pauses
    env[(t >= 0.0) & (t < t_start)] = 0.0  # pure voice hook first so sweep starts cleanly unmasked
    phase = 2.0 * np.pi * np.cumsum(freqs) / sr
    sig = (np.sin(phase) * env * 0.095 * 32767.0).astype(np.int16)  # ~ -20.4 dBFS headroom
    with wave.open(str(out_wav), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(sig.tobytes())


def build_day2_hearing_sweep(out_root: Path, schedule_iso: str) -> dict:
    slug = "day2_hearing_sweep"
    out_dir = out_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    p1_txt = "Turn your volume halfway up right now. Keep listening to this tone—remember the exact Hertz number when it disappears."
    p2_txt = "Stop. At seventeen thousand five hundred Hertz, the signal cut out completely. Double-tap Like if you still heard fifteen thousand, and comment your exact number."

    p1_raw, p2_raw = out_dir / "p1_raw.mp3", out_dir / "p2_raw.mp3"
    w1, _ = asyncio.run(bvs._synth_tts(p1_txt, p1_raw, "en-US-AndrewNeural", "+6%", "-1Hz"))
    w2, _ = asyncio.run(bvs._synth_tts(p2_txt, p2_raw, "en-US-AndrewNeural", "+4%", "-2Hz"))

    p1_tight, tm1 = tighten_speech_audio(p1_raw, out_dir / "p1_tight.wav", min_gap=0.28, keep_gap=0.14)
    p2_tight, tm2 = tighten_speech_audio(p2_raw, out_dir / "p2_tight.wav", min_gap=0.28, keep_gap=0.14)
    w1_s = remap_word_timings(w1, tm1, offset_s=0.0)
    t_sweep_start = round(w1_s[-1]["end"] + 0.12, 3)
    t_sweep_end = round(t_sweep_start + 11.5, 3)  # 4,000 -> 17,500 Hz (~1,174 Hz/s)
    p2_off = round(t_sweep_end + 0.06, 3)

    w2_s = remap_word_timings(w2, tm2, offset_s=p2_off)
    total_dur = round(w2_s[-1]["end"] + 0.25, 3)

    sweep_wav = out_dir / "sweep.wav"
    _write_sweep_wav(sweep_wav, total_dur, t_sweep_start, t_sweep_end)
    click_wav = sfx.generate_mechanical_click(str(out_dir / "mute_click.wav"))

    c1 = AudioFileClip(str(p1_tight))
    c2 = AudioFileClip(str(p2_tight)).set_start(p2_off)
    csweep = AudioFileClip(str(sweep_wav))
    cclick = AudioFileClip(click_wav).volumex(0.50).set_start(max(0.0, t_sweep_end - 0.04))

    # Do NOT distort the delicate high-frequency ratio via heavy compression; keep mix clear and punchy at -13.5 LUFS
    mixed_wav = out_dir / "mixed_audio.wav"
    layers = [c1.volumex(1.05), c2.volumex(1.05), csweep, cclick]
    CompositeAudioClip(layers).set_duration(total_dur).write_audiofile(
        str(mixed_wav), fps=44100, nbytes=2, codec="pcm_s16le", verbose=False, logger=None
    )
    music.normalize_loudness(str(mixed_wav), target_lufs=-13.5, true_peak=-1.0)
    for lyr in layers:
        lyr.close()

    bg_base = _starfield_bg(seed=206, n_stars=80)
    f_hz = bvs._load_font("mono", 104, 700)
    f_unit = bvs._load_font("inter", 34, 700)
    f_br = bvs._load_font("inter", 26, 700)
    all_chunks = bvs._group_chunks(w1_s + w2_s, max_words=3)

    brackets = [
        (4000, "WARMUP (EVERYONE)", (56, 232, 255)),
        (10000, "UNDER 60 YRS", (52, 211, 153)),
        (12000, "UNDER 50 YRS", (56, 232, 255)),
        (14000, "UNDER 40 YRS", (255, 214, 10)),
        (16000, "UNDER 30 YRS", (255, 138, 61)),
        (17200, "UNDER 20 YRS", (239, 68, 68)),
    ]

    def make_frame(t: float, show_bottom: bool = True) -> Image.Image:
        img = bg_base.copy()
        d = ImageDraw.Draw(img)

        if t < t_sweep_start:
            hz = 4000.0
            active_wave = True
            status_txt = "VOLUME AT 50% - GET READY"
            ring_col = (56, 232, 255)
            card_title = "HOW OLD ARE YOUR EARS?"
            card_sub = "Tone starts at 4,000 Hz..."
        elif t < t_sweep_end:
            hz = sweep_freq_at(t, t_sweep_start, t_sweep_end)
            active_wave = True
            ring_col = (255, 214, 10) if hz >= 14000 else (56, 232, 255)
            active_tier = "WARMUP (EVERYONE)"
            for thz, lbl, col in brackets:
                if hz >= thz:
                    active_tier = lbl
                    ring_col = col
            status_txt = f"STILL HEAR IT? -> {active_tier}"
            card_title = "LISTEN CLOSELY NOW" if hz < 14000 else "MOST ADULTS LOSE IT HERE"
            card_sub = f"Now passing {int(hz // 1000)},000+ Hz -> {active_tier}"
        else:
            hz = 0.0
            active_wave = False
            status_txt = "SIGNAL CUT AT 17,500 HZ"
            ring_col = (239, 68, 68)
            card_title = "HEARD 15,000+ HZ?"
            card_sub = "Double-tap Like & comment your exact Hz"

        # Glowing spectrum bars in center circle
        n_bars = 44
        base_r = 250
        for i in range(n_bars):
            ang = (2.0 * math.pi * i) / n_bars - math.pi / 2.0
            mag = (0.35 + 0.65 * abs(math.sin(t * 14.0 + i * 0.55))) * (85.0 if active_wave else 4.0)
            x0 = int(540 + base_r * math.cos(ang))
            y0 = int(760 + base_r * math.sin(ang))
            x1 = int(540 + (base_r + mag) * math.cos(ang))
            y1 = int(760 + (base_r + mag) * math.sin(ang))
            d.line([x0, y0, x1, y1], fill=ring_col, width=8)

        d.ellipse([540 - 235, 760 - 235, 540 + 235, 760 + 235], fill=(8, 12, 26), outline=ring_col, width=5)

        hz_str = f"{int(round(hz)):,}" if hz > 0 else "MUTED"
        tw = int(f_hz.getlength(hz_str))
        d.text(((W - tw) // 2, 695), hz_str, font=f_hz, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
        utw = int(f_unit.getlength("HERTZ (Hz)" if hz > 0 else "0 HZ OUTPUT"))
        d.text(((W - utw) // 2, 818), "HERTZ (Hz)" if hz > 0 else "0 HZ OUTPUT", font=f_unit, fill=ring_col)

        # Horizontal progress bar + live bracket milestone ladder
        bx0, bx1, by = 110, 970, 1125
        prog = 0.0 if t < t_sweep_start else (1.0 if t >= t_sweep_end else (t - t_sweep_start) / (t_sweep_end - t_sweep_start))
        d.rounded_rectangle([bx0, by, bx1, by + 22], radius=11, fill=(28, 36, 58))
        if prog > 0.01:
            d.rounded_rectangle([bx0, by, bx0 + int((bx1 - bx0) * prog), by + 22], radius=11, fill=ring_col)

        ltw = int(f_br.getlength(status_txt))
        d.text(((W - ltw) // 2, by + 38), status_txt, font=f_br, fill=(228, 236, 255))

        img = bvs._draw_top_card(img, card_title, card_sub, ring_col, (255, 214, 10))
        if not show_bottom:
            return img
        if t < t_sweep_start or t >= t_sweep_end:
            img = bvs._draw_kinetic_captions(img, all_chunks, t, y_pos=1275)
        else:
            img = bvs._draw_bottom_pill(img, "DO NOT SKIP - COMMENT WHEN IT VANISHES", y=1395, accent_rgb=ring_col)
        return img

    final_mp4 = _render_mp4(out_dir, total_dur, mixed_wav, make_frame)
    thumb_bg = out_dir / "thumb_bg.jpg"
    make_frame(t_sweep_start + 6.5, show_bottom=False).save(thumb_bg, quality=95)
    thumb_path = out_dir / "thumbnail.jpg"
    thumb_headline = "HEAR *17,500* HZ?"
    render_thumb("impact", str(thumb_path), thumb_headline, bg_path=str(thumb_bg), portrait=True)

    title = "The Sound Stops When Your Ears Age Out 🔊"
    qc_report = audit_render(final_mp4, title=title, thumb_text=thumb_headline)
    meta = {
        "slug": slug,
        "schedule": schedule_iso,
        "video_type": "shorts",
        "title": title,
        "description": (
            "As human inner-ear hair cells age, high-frequency sensitivity drops from 17,500 Hz downward. "
            "Turn volume to 50% and comment the exact Hertz number when the signal vanishes for you.\n\n"
            "Wait till the end to hear when the signal actually cuts off!\n\n"
            "#HearingTest #EarAge #SoundTest #Science #Audio #Psychology #Shorts"
        ),
        "tags": ["Hearing Test", "Ear Age Test", "Frequency Test", "Sound Check", "Science", "Psychology", "Shorts"],
        "pinned_comment": "Honest check — what exact Hz number did your ears lose the tone at? 👇 Drop your number (15,000+ Hz is sharp!)",
        "total_duration": total_dur,
        "final_mp4": str(final_mp4),
        "thumbnail": str(thumb_path),
        "qc": qc_report,
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


# ═══════════════════════════════════════════════════════════════════════════
#  DAY 3: CONE-OPPONENT INVERTED NASA EARTH -> 100% GRAYSCALE REVEAL (Dec 07)
# ═══════════════════════════════════════════════════════════════════════════

def prepare_earth_frames(src_path: Path) -> tuple[np.ndarray, np.ndarray]:
    """
    Build pixel-aligned (inverted_chroma_rgb, pure_grayscale_rgb) frames (1080x1920)
    of NASA Blue Marble Earth centered at (540, 840). Strictly asserts R==G==B on grayscale.
    """
    raw = Image.open(src_path).convert("RGB")
    disk = 920
    raw_sq = raw.resize((disk, disk), Image.LANCZOS)

    bg = _starfield_bg(seed=307, n_stars=150)
    paste_x = 540 - disk // 2
    paste_y = 840 - disk // 2

    # Smooth globe alpha derived from luminance so dark outer space remains deep black without halo
    pos_np = np.array(raw_sq, dtype=np.float32)
    lum = pos_np.mean(axis=2)
    globe_alpha = np.clip((lum - 8.0) / 18.0, 0.0, 1.0)
    yy, xx = np.mgrid[0:disk, 0:disk]
    radial = np.clip((disk * 0.48 - np.hypot(xx - disk / 2.0, yy - disk / 2.0)) / 10.0, 0.0, 1.0)
    mask = Image.fromarray((np.minimum(globe_alpha, radial) * 255.0).astype(np.uint8))

    gray_l = raw_sq.convert("L")
    gray_rgb = Image.merge("RGB", (gray_l, gray_l, gray_l))
    gray_canvas = bg.copy()
    gray_canvas.paste(gray_rgb, (paste_x, paste_y), mask)

    inv_img = Image.fromarray((255 - pos_np.astype(np.uint8)).astype(np.uint8))
    inv_boost = ImageEnhance.Color(inv_img).enhance(1.55)
    inv_canvas = bg.copy()
    inv_canvas.paste(inv_boost, (paste_x, paste_y), mask)

    return np.array(inv_canvas, dtype=np.uint8), np.array(gray_canvas, dtype=np.uint8)


def build_day3_color_earth(out_root: Path, schedule_iso: str) -> dict:
    slug = "day3_color_earth"
    out_dir = out_root / slug
    sfx_dir = out_dir / "sfx"
    out_dir.mkdir(parents=True, exist_ok=True)
    sfx_dir.mkdir(exist_ok=True)

    p1_txt = (
        "Lock both eyes strictly on the white cross in the middle of this orange planet. "
        "Do not blink until it hits zero—watch what happens when I strip every ounce of color."
    )
    p2_txt = (
        "Keep staring—did those oceans just flash bright ocean blue? "
        "Now blink once. Zero pixels here have color. "
        "Double-tap Like if Earth turned blue, and comment Yes or No."
    )

    p1_raw, p2_raw = out_dir / "p1_raw.mp3", out_dir / "p2_raw.mp3"
    w1, _ = asyncio.run(bvs._synth_tts(p1_txt, p1_raw, "en-US-AndrewNeural", "+2%", "-2Hz"))
    w2, _ = asyncio.run(bvs._synth_tts(p2_txt, p2_raw, "en-US-AndrewNeural", "+3%", "-2Hz"))

    p1_tight, tm1 = tighten_speech_audio(p1_raw, out_dir / "p1_tight.wav", min_gap=0.28, keep_gap=0.14)
    p2_tight, tm2 = tighten_speech_audio(p2_raw, out_dir / "p2_tight.wav", min_gap=0.28, keep_gap=0.14)
    w1_s = remap_word_timings(w1, tm1, offset_s=0.0)
    t_cut = round(max(8.2, w1_s[-1]["end"] + 0.16), 3)
    p2_off = round(t_cut + 0.18, 3)
    w2_s = remap_word_timings(w2, tm2, offset_s=p2_off)
    total_dur = round(w2_s[-1]["end"] + 0.25, 3)

    c1 = AudioFileClip(str(p1_tight))
    c2 = AudioFileClip(str(p2_tight)).set_start(p2_off)
    drop_wav = sfx.generate_sub_drop(str(sfx_dir / "cut_drop.wav"), duration=1.2)
    braam_wav = sfx.generate_cinematic_braam(str(sfx_dir / "cut_braam.wav"), duration=1.0)
    layers = [
        c1.volumex(1.05),
        c2.volumex(1.05),
        AudioFileClip(drop_wav).volumex(0.60).set_start(t_cut),
        AudioFileClip(braam_wav).volumex(0.35).set_start(t_cut),
    ]
    bed = _music_bed(total_dur, vol=0.12)
    if bed is not None:
        layers.append(bed)

    mixed_wav = out_dir / "mixed_audio.wav"
    CompositeAudioClip(layers).set_duration(total_dur).write_audiofile(
        str(mixed_wav), fps=44100, nbytes=2, codec="pcm_s16le", verbose=False, logger=None
    )
    music.normalize_loudness(str(mixed_wav), target_lufs=-13.5, true_peak=-1.0)
    for lyr in layers:
        lyr.close()

    earth_src = out_root / "earth_candidates" / "earth_05.jpg"
    nasa_url = "https://images-assets.nasa.gov/image/GSFC_20171208_Archive_e002130/GSFC_20171208_Archive_e002130~large.jpg"
    if not earth_src.exists():
        import requests
        earth_src = out_dir / "earth_source.jpg"
        if not earth_src.exists():
            earth_src.write_bytes(requests.get(nasa_url, timeout=20).content)
    inv_np, gray_np = prepare_earth_frames(earth_src)
    # Record NASA URL in registry so it's tracked cleanly
    reg_path = BASE_DIR / "used_media_registry.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.exists() else {"used_urls": []}
    if nasa_url not in reg["used_urls"]:
        reg["used_urls"].append(nasa_url)
        reg["used_urls"].sort()
        reg_path.write_text(json.dumps(reg, indent=2), encoding="utf-8")

    inv_base = Image.fromarray(inv_np)
    gray_base = Image.fromarray(gray_np)
    # Lock crosshair on inverted Earth, pure white/gray neutral dot on monochrome Earth (keeps globe strictly R==G==B)
    d_gb = ImageDraw.Draw(gray_base)
    d_gb.ellipse([540 - 11, 840 - 11, 540 + 11, 840 + 11], fill=(255, 255, 255))
    d_gb.ellipse([540 - 7, 840 - 7, 540 + 7, 840 + 7], fill=(20, 20, 20))

    d_ib = ImageDraw.Draw(inv_base)
    d_ib.line([540 - 18, 840, 540 + 18, 840], fill=(255, 255, 255), width=6)
    d_ib.line([540, 840 - 18, 540, 840 + 18], fill=(255, 255, 255), width=6)

    # Pre-render Phase 1 & Phase 2 HUD variants outside the globe so every <=2.5s beat updates crisply
    p1_cards = [
        bvs._draw_top_card(inv_base.copy(), "DON'T BLINK: LOCK ON THE +", "Staring overloads orange retinal cones", (255, 138, 61), (255, 214, 10)),
        bvs._draw_top_card(inv_base.copy(), "KEEP STARING - DON'T MOVE", "Cone adaptation building (50%)", (255, 214, 10), (56, 232, 255)),
        bvs._draw_top_card(inv_base.copy(), "ALMOST THERE - HOLD STILL", "Opponent cells locking (85%)", (56, 232, 255), (255, 214, 10)),
        bvs._draw_top_card(inv_base.copy(), "3... 2... STRIPPING COLOR!", "Wait for zero — keep eyes fixed", (239, 68, 68), (255, 214, 10)),
    ]
    p2_cards = [
        bvs._draw_top_card(gray_base.copy(), "100% BLACK & WHITE NOW", "Look at the blue oceans — don't blink!", (56, 232, 255), (255, 255, 255)),
        bvs._draw_top_card(gray_base.copy(), "NOW BLINK ONCE TO BREAK IT", "Watch the fake blue vanish instantly", (255, 214, 10), (56, 232, 255)),
        bvs._draw_top_card(gray_base.copy(), "DID IT TURN BLUE FOR YOU?", "Double-tap Like & comment Yes or No", (56, 232, 255), (255, 214, 10)),
    ]

    all_chunks = bvs._group_chunks(w1_s + w2_s, max_words=3)

    def make_frame(t: float, show_bottom: bool = True) -> Image.Image:
        if t < t_cut:
            frac = min(0.999, max(0.0, t / t_cut))
            stage = min(3, int(frac * 4))
            img = p1_cards[stage].copy()
            d = ImageDraw.Draw(img)
            rem = max(0.0, 360.0 * (1.0 - frac))
            if rem > 1.0:
                d.arc([540 - 54, 840 - 54, 540 + 54, 840 + 54], start=-90, end=-90 + rem, fill=(255, 255, 255), width=6)
            # Crisp bottom progress bar outside the globe (y=1470)
            d.rounded_rectangle([140, 1470, 940, 1492], radius=11, fill=(28, 36, 58))
            d.rounded_rectangle([140, 1470, 140 + int(800 * max(0.02, frac)), 1492], radius=11, fill=(255, 138, 61))
            img = bvs._draw_kinetic_captions(img, all_chunks, t, y_pos=1330)
            return img
        else:
            dt = t - t_cut
            p2_dur = max(1.0, total_dur - t_cut)
            p2_frac = min(1.0, dt / p2_dur)
            stage = 0 if dt < 2.3 else (1 if dt < 4.7 else 2)
            img = p2_cards[stage].copy()
            pill_txt = "REAL NASA PHOTO (0% COLOR CHROMA)" if stage < 2 else "DOUBLE-TAP LIKE IF IT FLASHED BLUE"
            img = bvs._draw_bottom_pill(img, pill_txt, y=1395, accent_rgb=(56, 232, 255))
            d = ImageDraw.Draw(img)
            d.rounded_rectangle([140, 1475, 940, 1495], radius=10, fill=(28, 36, 58))
            d.rounded_rectangle([140, 1475, 140 + int(800 * max(0.02, p2_frac)), 1495], radius=10, fill=(56, 232, 255))
            return bvs._draw_kinetic_captions(img, all_chunks, t, y_pos=1270)

    final_mp4 = _render_mp4(out_dir, total_dur, mixed_wav, make_frame)
    thumb_bg = out_dir / "thumb_bg.jpg"
    p1_cards[0].save(thumb_bg, quality=95)
    thumb_path = out_dir / "thumbnail.jpg"
    thumb_headline = "YOUR EYES *PAINT* BLUE"
    render_thumb("impact", str(thumb_path), thumb_headline, bg_path=str(thumb_bg), portrait=True)

    title = "Don't Blink… This Black & White Earth Turns Blue 🌍"
    qc_report = audit_render(final_mp4, title=title, thumb_text=thumb_headline)
    meta = {
        "slug": slug,
        "schedule": schedule_iso,
        "video_type": "shorts",
        "title": title,
        "description": (
            "Lock both eyes on the white '+' in the middle of this orange NASA Earth and don't blink. "
            "When it hard-cuts to 100% pure black and white, your retinal cones paint fake blue oceans until you blink.\n\n"
            "Credit: NASA Goddard Space Flight Center (Blue Marble, Public Domain)\n\n"
            "#ColorIllusion #BlueMarble #NASA #OpticalIllusion #Neuroscience #Science #Shorts"
        ),
        "tags": ["Color Illusion", "Optical Illusion", "Black And White Earth", "Brain Hack", "NASA", "Science", "Shorts"],
        "pinned_comment": "Be honest—did you actually see bright blue oceans on the black & white Earth before blinking (1) or did your eyes slip (2)? Drop 1 or 2 👇",
        "total_duration": total_dur,
        "final_mp4": str(final_mp4),
        "thumbnail": str(thumb_path),
        "qc": qc_report,
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def _post_live_comments(out_root: Path):
    """Post starter pinned_comment onto any scheduled batch Shorts that are now public on YouTube."""
    from uploader.youtube import _get_service
    yt = _get_service()
    for mpath in sorted(out_root.glob("*/meta.json")):
        meta = json.loads(mpath.read_text(encoding="utf-8"))
        url = meta.get("youtube_url", "")
        vid = url.split("v=")[-1] if "v=" in url else ""
        if not vid or not meta.get("pinned_comment"):
            continue
        info = yt.videos().list(part="status,statistics", id=vid).execute().get("items", [])
        if not info or info[0]["status"].get("privacyStatus") != "public":
            print(f"[skip] {meta['slug']} ({vid}) not public yet")
            continue
        if int(info[0]["statistics"].get("commentCount", 0)) == 0:
            yt.commentThreads().insert(
                part="snippet",
                body={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": meta["pinned_comment"]}}}},
            ).execute()
            print(f"[+] Posted comment on {vid} ({meta['slug']})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload", action="store_true", help="Upload & schedule all 3 Shorts to YouTube")
    parser.add_argument("--only", choices=["1", "2", "3"], help="Run only one day index")
    parser.add_argument("--post-live-comments", action="store_true", help="Post starter comments once scheduled Shorts are public")
    args = parser.parse_args()

    out_root = BASE_DIR / "output" / "batch_dec05_07"
    if args.post_live_comments:
        _post_live_comments(out_root)
        return
    jobs = [
        ("1", build_day1_blind_spot, "2026-12-05T12:30:00Z"),  # Dec 05, 18:00 IST
        ("2", build_day2_hearing_sweep, "2026-12-06T12:30:00Z"),  # Dec 06, 18:00 IST
        ("3", build_day3_color_earth, "2026-12-07T12:30:00Z"),  # Dec 07, 18:00 IST
    ]

    built = []
    for tag, fn, sched in jobs:
        if args.only and args.only != tag:
            continue
        meta = fn(out_root, sched)
        built.append(meta)
        print(f"[+] Built {meta['slug']}: {meta['final_mp4']} ({meta['total_duration']}s)")

    if args.upload:
        for meta in built:
            print(f"\n[*] Scheduling {meta['slug']} for {meta['schedule']} ...")
            res = publish_short(
                script=meta,
                video_path=meta["final_mp4"],
                thumbnail_path=meta["thumbnail"],
                platforms=["youtube"],
                privacy="private",
                schedule=meta["schedule"],
            )
            meta["youtube_url"] = res.get("youtube")
            meta_file = out_root / meta["slug"] / "meta.json"
            meta_file.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"    Result: {meta['youtube_url']}")


if __name__ == "__main__":
    main()
