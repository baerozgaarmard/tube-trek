# Baerozgaarmard Design System

- **Updated:** 2026-12-05
- **Personality:** Visceral, scientific, high-contrast, interactive — *"reality check you can feel on your screen in under 30 seconds."*

## Visual Decisions
- **Background (`#060A16`):** Deep cosmic obsidian instead of washed-out grey overlays (`0.36` darkening banned). Why: preserves max contrast on mobile feeds so visual tests and NASA imagery pop at frame `0.00s`.
- **Text (`#FFFFFF`) & Accent (`#FFD60A` / `#38E8FF`):** Crisp white captions/labels (`> 12:1` contrast) with `#FFD60A` gold keyword highlights and `#38E8FF` cyan telemetry/UI accents.
- **Typography:** `Archivo Black` headlines, `Inter` sublines/pills, `JetBrains Mono` live telemetry counters (`Hz`, timers).
- **Safe Margins (`1080×1920` Shorts):** Keep primary visual anchors centered near `(540, 840)`, interactive objects inside `x <= 910px` (clear of right-side Like/Share icons), and all kinetic captions/pills above `y = 1450px` (clear of bottom title/player HUD).

## Audio & Pacing Rules
- **Loudness:** Target `-13.5 LUFS`, `-1.0 dBTP` true peak (no quiet `-20 LUFS` mixes).
- **Tightening (`ytb-edit-kit`):** Trim accidental dead air `> 0.30s` to `<= 0.22s` cleanly unless explicitly marked as an intentional shock hold; audio starts within `<= 0.05s` of frame `0`.
- **Visual Hold Limit (`max_hold: 3.5s`):** Never leave a frame visually static for `> 3.5–4.5s` without a real visual beat change, telemetry step, or hard cut.

## Never List
- Never repeat the video title verbatim inside a thumbnail or wrap Shorts in muddy dark pillarboxes with top `@handle` spam.
- Never publish generic dark stock/NASA slideshows or static `.jpg` fallbacks in Section 1.
- Never use AI script clichés (*"Astronomers spent decades..."*, *"Here's the part nobody talks about"*, *"In today's world"*, *"game-changer"*) or robotic `BrianMultilingualNeural`.
- Never allow SFX to overlap or mask spoken words (verified via `faster-whisper` render check).
