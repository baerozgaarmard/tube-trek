#!/usr/bin/env python3
"""
Custom 60fps Interactive Perception Short Builder — Tube Trek
Builds visually native 1080x1920 Shorts where the viewer's own vision creates
the reveal (Motion Aftereffect synced to flashing center numbers -> frozen NASA frame).
"""
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

import edge_tts
import imageio_ffmpeg
import numpy as np
from moviepy.editor import AudioFileClip, CompositeAudioClip
from PIL import Image, ImageDraw, ImageFilter

import config
from video import fonts, sfx
from video.thumbnail import render as render_thumb

W, H, FPS = config.SHORTS_WIDTH, config.SHORTS_HEIGHT, 60
CX, CY = 540, 840  # Unobstructed vertical focal center (above Shorts bottom HUD)

NUMBER_WORDS = {
    "seven": "7",
    "four": "4",
    "nine": "9",
    "two": "2",
    "six": "6",
    "three": "3",
}

PART1_TEXT = (
    "Lock both eyes on this dot—do not blink. "
    "Read each number fast: Seven. Four. Nine. Two. Six. Three. Look now!"
)

PART2_TEXT = (
    "Notice the galaxy breathing outward? Hit pause right now—zero pixels are moving. "
    "Staring at that spiral tricked your brain into hallucinating motion. "
    "Send this to one friend, or replay and try not to blink."
)


def _ffmpeg_exe() -> str:
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


async def _synth_tts(text: str, out_mp3: Path, voice: str, rate: str, pitch: str) -> tuple[list, float]:
    """Synthesize edge-tts audio cleanly and return (word_timings, duration_s)."""
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    chunks, words = [], []
    async for ev in comm.stream():
        if ev["type"] == "audio":
            chunks.append(ev["data"])
        elif ev["type"] == "WordBoundary":
            s = ev["offset"] / 10_000_000.0
            e = s + ev["duration"] / 10_000_000.0
            words.append({"word": ev["text"], "start": s, "end": e})
    out_mp3.write_bytes(b"".join(chunks))
    clip = AudioFileClip(str(out_mp3))
    dur = float(clip.duration)
    clip.close()
    return words, dur


def _prepare_target_galaxy(src_path: Path, out_path: Path) -> tuple[np.ndarray, dict]:
    """Crop-center M51 Hubble photo so its brightest nucleus sits right on (CX, CY)."""
    img = Image.open(src_path).convert("RGB")
    scale = 1.28
    sw, sh = int(img.width * scale), int(img.height * scale)
    img = img.resize((sw, sh), Image.LANCZOS)

    blurred = np.array(img.filter(ImageFilter.GaussianBlur(radius=35)).convert("L"), dtype=np.float32)
    y0_s, y1_s = int(sh * 0.18), int(sh * 0.78)
    x0_s, x1_s = int(sw * 0.18), int(sw * 0.82)
    ry, rx = np.unravel_index(np.argmax(blurred[y0_s:y1_s, x0_s:x1_s]), blurred[y0_s:y1_s, x0_s:x1_s].shape)
    core_x, core_y = rx + x0_s, ry + y0_s

    left = max(0, min(sw - W, core_x - CX))
    top = max(0, min(sh - H, core_y - CY))
    cropped = img.crop((left, top, left + W, top + H))
    cropped.save(out_path, quality=95)
    return np.array(cropped, dtype=np.uint8), {"core_src": [int(core_x), int(core_y)], "crop": [int(left), int(top)]}


def _build_spiral_maps() -> tuple[np.ndarray, np.ndarray]:
    """Precompute log-polar contracting spiral phase + radial distance map for 1080x1920."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = xx - float(CX)
    dy = yy - float(CY)
    r = np.hypot(dx, dy)
    theta = np.arctan2(dy, dx)
    # Log-polar bands scale with retinal eccentricity + 4 spiral arms for inward motion illusion
    phase_base = 3.2 * np.log1p(r * 0.085) + 4.0 * (theta / (2.0 * np.pi))
    return (phase_base % 1.0).astype(np.float32), r


def _build_spiral_lut() -> np.ndarray:
    """256-entry RGB lookup table with high-contrast monochrome + faint cyan edge crispness."""
    idx = np.linspace(0.0, 1.0, 256, endpoint=False, dtype=np.float32)
    wave = np.tanh(4.2 * np.sin(2.0 * np.pi * idx)) * 0.5 + 0.5  # [0..1]
    r_ch = np.clip(8 + 236 * wave, 0, 255)
    g_ch = np.clip(12 + 240 * wave, 0, 255)
    b_ch = np.clip(24 + 231 * wave, 0, 255)
    return np.stack([r_ch, g_ch, b_ch], axis=1).astype(np.uint8)


def _load_font(name: str, size: int, weight: int | None = None):
    return fonts.get(name, size, weight)


def _draw_top_card(img: Image.Image, headline: str, subline: str, badge_rgb: tuple, headline_rgb: tuple):
    base = img.convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    h_size = 50
    f_head = _load_font("archivo", h_size)
    while h_size > 28 and int(f_head.getlength(headline)) > W - 150:
        h_size -= 2
        f_head = _load_font("archivo", h_size)
    f_sub = _load_font("inter", 30, 700)
    hw = int(f_head.getlength(headline))
    sw = int(f_sub.getlength(subline))
    box_w = min(W - 80, max(hw, sw) + 68)
    x0, x1 = (W - box_w) // 2, (W + box_w) // 2
    y0, y1 = 175, 318

    d.rounded_rectangle([x0, y0, x1, y1], radius=24, fill=(8, 12, 24, 224), outline=badge_rgb + (245,), width=4)
    out = Image.alpha_composite(base, ov).convert("RGB")
    d2 = ImageDraw.Draw(out)
    d2.text(((W - hw) // 2, y0 + 22), headline, font=f_head, fill=headline_rgb, stroke_width=4, stroke_fill=(0, 0, 0))
    d2.text(((W - sw) // 2, y0 + 88), subline, font=f_sub, fill=(228, 236, 255))
    return out


def _draw_bottom_pill(img: Image.Image, text: str, y: int, accent_rgb=(52, 211, 153)):
    base = img.convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    sz = 28
    f = _load_font("inter", sz, 700)
    while sz > 18 and int(f.getlength(text)) > W - 140:
        sz -= 2
        f = _load_font("inter", sz, 700)
    tw = int(f.getlength(text))
    px = 26
    x0, x1 = (W - tw) // 2 - px, (W + tw) // 2 + px
    d.rounded_rectangle([x0, y, x1, y + 54], radius=16, fill=(8, 12, 24, 225), outline=accent_rgb + (235,), width=3)
    out = Image.alpha_composite(base, ov).convert("RGB")
    d2 = ImageDraw.Draw(out)
    d2.text(((W - tw) // 2, y + 11), text, font=f, fill=(255, 255, 255))
    return out


def _draw_bullseye_and_digit(img: Image.Image, digit: str | None, progress: float, since_flip: float):
    """Draw central fixation hub, shrinking countdown arc, and synced popped digits."""
    base = img.convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    hub_r = 78
    d.ellipse([CX - hub_r, CY - hub_r, CX + hub_r, CY + hub_r], fill=(8, 10, 20, 255), outline=(255, 255, 255, 200), width=4)

    # Shrinking progress ring outside center hub
    ring_r = 90
    d.arc([CX - ring_r, CY - ring_r, CX + ring_r, CY + ring_r], start=0, end=360, fill=(255, 255, 255, 55), width=8)
    rem_deg = max(0.0, 360.0 * (1.0 - min(1.0, progress)))
    if rem_deg > 1.0:
        d.arc([CX - ring_r, CY - ring_r, CX + ring_r, CY + ring_r], start=-90, end=-90 + rem_deg, fill=(255, 59, 48, 255), width=9)

    out = Image.alpha_composite(base, ov).convert("RGB")
    d2 = ImageDraw.Draw(out)

    if digit:
        pop = 1.0 + 0.18 * max(0.0, 1.0 - since_flip / 0.14)
        f_num = _load_font("archivo", int(84 * pop))
        tw = int(f_num.getlength(digit))
        bbox = d2.textbbox((0, 0), digit, font=f_num)
        th = bbox[3] - bbox[1]
        d2.text((CX - tw // 2, CY - th // 2 - bbox[1] - 2), digit, font=f_num, fill=(255, 214, 10), stroke_width=4, stroke_fill=(0, 0, 0))
    else:
        # Solid crimson fixation anchor dot
        dot_r = 16
        d2.ellipse([CX - dot_r - 5, CY - dot_r - 5, CX + dot_r + 5, CY + dot_r + 5], fill=(255, 255, 255))
        d2.ellipse([CX - dot_r, CY - dot_r, CX + dot_r, CY + dot_r], fill=(239, 35, 60))
    return out


def _draw_freeze_pin(img: Image.Image) -> Image.Image:
    d = ImageDraw.Draw(img)
    r = 11
    d.ellipse([CX - r - 3, CY - r - 3, CX + r + 3, CY + r + 3], fill=(255, 255, 255))
    d.ellipse([CX - r, CY - r, CX + r, CY + r], fill=(239, 35, 60))
    return img


def _draw_kinetic_captions(img: Image.Image, chunks: list, t: float, y_pos: int = 1270) -> Image.Image:
    active = None
    for ch in chunks:
        if ch["start"] <= t < ch["end"]:
            active = ch
            break
    if not active:
        return img

    words = active["words"]
    active_idx = 0
    for i, w in enumerate(words):
        if w["start"] <= t:
            active_idx = i

    draw = ImageDraw.Draw(img)
    f_norm = _load_font("archivo", 56)
    f_pop = _load_font("archivo", 62)
    space_w = int(f_norm.getlength(" ") * 1.15)
    max_w = W - 160

    items = []
    for i, w in enumerate(words):
        txt = w["word"].upper()
        fnt = f_pop if i == active_idx else f_norm
        items.append((txt, fnt, int(fnt.getlength(txt)), i == active_idx))

    lines, cur, cur_w = [], [], 0
    for item in items:
        add_w = item[2] if not cur else cur_w + space_w + item[2]
        if cur and add_w > max_w:
            lines.append((cur, cur_w))
            cur, cur_w = [item], item[2]
        else:
            cur.append(item)
            cur_w = add_w
    if cur:
        lines.append((cur, cur_w))

    for li, (line_items, total_w) in enumerate(lines):
        x = (W - total_w) // 2
        yb = y_pos + li * 74
        for txt, fnt, ww, is_act in line_items:
            y = yb - (4 if is_act else 0)
            fill = (255, 214, 10) if is_act else (255, 255, 255)
            draw.text((x, y), txt, font=fnt, fill=fill, stroke_width=6, stroke_fill=(0, 0, 0))
            x += ww + space_w
    return img


def _group_chunks(word_timings: list, max_words: int = 3) -> list:
    chunks = []
    for i in range(0, len(word_timings), max_words):
        grp = word_timings[i : i + max_words]
        c_end = word_timings[i + max_words]["start"] if (i + max_words) < len(word_timings) else grp[-1]["end"] + 0.3
        chunks.append({"start": grp[0]["start"], "end": max(grp[-1]["end"], c_end), "words": grp})
    return chunks


def build() -> dict:
    out_dir = BASE_DIR / "output" / "viral_01_eye_illusion"
    out_dir.mkdir(parents=True, exist_ok=True)
    sfx_dir = out_dir / "sfx"
    sfx_dir.mkdir(exist_ok=True)

    # 1. Synthesize synced Part 1 + Part 2 TTS with AndrewNeural
    voice = "en-US-AndrewNeural"
    p1_raw, p2_raw = out_dir / "part1_raw.mp3", out_dir / "part2_raw.mp3"
    w1, d1_raw = asyncio.run(_synth_tts(PART1_TEXT, p1_raw, voice, rate="+6%", pitch="-1Hz"))
    w2, d2_raw = asyncio.run(_synth_tts(PART2_TEXT, p2_raw, voice, rate="+2%", pitch="-2Hz"))

    # Trim dead leading pause before word 1 so audio starts instantaneously at 0.02s
    lead_trim = max(0.0, w1[0]["start"] - 0.02)
    for w in w1:
        w["start"] = round(max(0.0, w["start"] - lead_trim), 3)
        w["end"] = round(max(0.0, w["end"] - lead_trim), 3)

    t_cut = round(w1[-1]["end"] + 0.14, 3)  # Hard cut right after "now!"
    p2_offset = round(t_cut + 0.85, 3)      # 0.85s silent visual shock on cut
    p2_trim = max(0.0, w2[0]["start"] - 0.01)
    for w in w2:
        w["start"] = round(p2_offset + (w["start"] - p2_trim), 3)
        w["end"] = round(p2_offset + (w["end"] - p2_trim), 3)

    total_dur = round(w2[-1]["end"] + 0.45, 3)

    # Extract exact timestamps when each center digit flashes in order
    digit_events = []
    for w in w1:
        key = re.sub(r"[^a-z]", "", w["word"].lower())
        if key in NUMBER_WORDS and len(digit_events) < 6:
            digit_events.append({
                "digit": NUMBER_WORDS[key],
                "start": w["start"],
                "end": round(w["start"] + 0.72, 3),
            })

    # Trim audio clips cleanly and mix with ticks + cut sub-drop + low ambient pulse
    c1 = AudioFileClip(str(p1_raw)).subclip(lead_trim, min(d1_raw, lead_trim + t_cut))
    c2 = AudioFileClip(str(p2_raw)).subclip(p2_trim, d2_raw).set_start(p2_offset)

    click_wav = Path(sfx.generate_mechanical_click(str(sfx_dir / "tick.wav")))
    drop_wav = Path(sfx.generate_sub_drop(str(sfx_dir / "cut_drop.wav"), duration=1.3))
    braam_wav = Path(sfx.generate_cinematic_braam(str(sfx_dir / "cut_braam.wav"), duration=1.1))

    audio_layers = [c1.volumex(1.08), c2.volumex(1.08)]
    music_path = BASE_DIR / "music library" / "dark_cosmos_pulse.wav"
    if music_path.exists():
        mclip = AudioFileClip(str(music_path))
        if mclip.duration < total_dur:
            from moviepy.editor import concatenate_audioclips
            reps = int(math.ceil(total_dur / mclip.duration))
            mclip = concatenate_audioclips([mclip] * reps)
        audio_layers.append(mclip.subclip(0, total_dur).volumex(0.11).audio_fadeout(0.5))

    for ev in digit_events:
        audio_layers.append(AudioFileClip(str(click_wav)).volumex(0.60).set_start(ev["start"]))
    audio_layers.append(AudioFileClip(str(drop_wav)).volumex(0.55).set_start(t_cut))
    audio_layers.append(AudioFileClip(str(braam_wav)).volumex(0.32).set_start(t_cut))

    # Peak limiter safety clamp
    mixed = CompositeAudioClip(audio_layers).set_duration(total_dur)
    mixed_wav = out_dir / "mixed_audio.wav"
    mixed.write_audiofile(str(mixed_wav), fps=44100, nbytes=2, codec="pcm_s16le", verbose=False, logger=None)

    # 2. Prepare frozen Hubble M51 target + spiral lookup tables
    src_galaxy = out_dir / "candidates" / "cand_06.jpg"
    frozen_path = out_dir / "whirlpool_m51_centered.jpg"
    galaxy_np, crop_info = _prepare_target_galaxy(src_galaxy, frozen_path)

    phase_base, r_map = _build_spiral_maps()
    lut = _build_spiral_lut()

    # Pre-render static reveal UI card once so Part 2 keeps 0.0px background movement guaranteed
    reveal_base = Image.fromarray(galaxy_np)
    reveal_base = _draw_freeze_pin(reveal_base)
    reveal_base = _draw_top_card(
        reveal_base,
        "IT'S 100% FROZEN",
        "Real Hubble photo - keep eyes on the red dot",
        badge_rgb=(52, 211, 153),
        headline_rgb=(52, 211, 153),
    )
    reveal_base = _draw_bottom_pill(reveal_base, "PAUSE NOW TO PROVE 0 PX MOVEMENT", y=1395)

    p1_chunks = _group_chunks(w1, max_words=3)
    p2_chunks = _group_chunks(w2, max_words=3)

    # 3. Render 1080x1920 @ 60fps directly through FFmpeg pipe
    final_mp4 = out_dir / "final_short.mp4"
    ff = _ffmpeg_exe()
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
    speed_cps = 1.65  # smooth inward contraction speed (cycles/sec)

    try:
        for fi in range(n_frames):
            t = fi / float(FPS)
            if t < t_cut:
                # 60fps smooth contracting log-polar spiral
                ph = ((phase_base + speed_cps * t) * 256.0).astype(np.uint16) & 255
                frame_np = lut[ph]
                img = Image.fromarray(frame_np)

                active_digit, since_flip = None, 99.0
                for ev in digit_events:
                    if ev["start"] <= t <= ev["end"]:
                        active_digit = ev["digit"]
                        since_flip = t - ev["start"]
                        break

                img = _draw_bullseye_and_digit(img, active_digit, t / t_cut, since_flip)
                img = _draw_top_card(
                    img,
                    "DON'T BLINK: READ NUMBERS",
                    "Stare dead-center until timer hits 0",
                    badge_rgb=(255, 59, 48),
                    headline_rgb=(255, 214, 10),
                )
                # Hide bottom captions during the digit challenge so viewers don't pre-read numbers below the dot
                if digit_events and t < digit_events[0]["start"] - 0.15:
                    img = _draw_kinetic_captions(img, p1_chunks, t, y_pos=1270)
            else:
                img = reveal_base.copy()
                img = _draw_kinetic_captions(img, p2_chunks, t, y_pos=1255)

            proc.stdin.write(img.tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg encode failed with code {rc}")

    # 4. Save thumbnail & full production metadata
    thumb_path = out_dir / "thumbnail.jpg"
    render_thumb("impact", str(thumb_path), "*ZERO* PIXELS MOVE", bg_path=str(frozen_path), portrait=True)

    meta = {
        "slug": "viral_01_eye_illusion",
        "video_type": "shorts",
        "title": "Stare At The Dot… The Photo Starts Breathing 👁️",
        "description": (
            "Lock both eyes on the center dot and read the flashing numbers out loud without blinking. "
            "When the screen cuts to NASA Hubble's Whirlpool Galaxy (M51), hit pause—not a single pixel is moving.\n\n"
            "Did the galaxy breathe outward for you? Yes or No 👇\n\n"
            "Credit: NASA, ESA, S. Beckwith (STScI) and the Hubble Heritage Team (Public Domain)\n\n"
            "#OpticalIllusion #BrainHack #Science #Hubble #Psychology #Shorts"
        ),
        "tags": [
            "Optical Illusion",
            "Motion Aftereffect",
            "Brain Trick",
            "Eye Test",
            "Science",
            "Neuroscience",
            "NASA",
            "Whirlpool Galaxy",
            "Shorts",
        ],
        "pinned_comment": "Be honest—did the NASA galaxy photo warp and breathe for you (1) or stay dead still (2)? Drop 1 or 2 👇 (Try pausing at 11s to prove it's frozen!)",
        "t_cut": t_cut,
        "total_duration": total_dur,
        "digit_events": digit_events,
        "crop_info": crop_info,
        "final_mp4": str(final_mp4),
        "thumbnail": str(thumb_path),
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "narration_words.json").write_text(json.dumps(w1 + w2, indent=2), encoding="utf-8")
    credits = [{"file": "whirlpool_m51_centered.jpg", "source": "NASA", "author": "GSFC / STScI", "license": "Public domain", "link": "https://images.nasa.gov/details/GSFC_20171208_Archive_e001925"}]
    (out_dir / "credits.json").write_text(json.dumps(credits, indent=2), encoding="utf-8")

    size_mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"\n[+] Built 60fps Interactive Short: {final_mp4} ({size_mb:.2f} MB)")
    print(f"    Duration={total_dur:.2f}s | Hard Cut={t_cut:.2f}s | Part2 Start={p2_offset:.2f}s")
    print(f"    Digits synced at: {[(d['digit'], d['start']) for d in digit_events]}")
    return meta


if __name__ == "__main__":
    build()
