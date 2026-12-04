# Studio Analytics & Retention Audit: Peak Winners vs Recovery Trio (Dec 04, 2026)

- **Date**: 2026-12-04 (17:25 IST)
- **Channel**: `Baerozgaarmard` (`@baerozgaarmard`) — **28,387 views**, **96 subscribers**, **66 videos**
- **Data Sources**: Restored full-scope YouTube Data API + YouTube Studio Analytics (`youtube.force-ssl`, `yt-analytics.readonly`) exported at `2026-12-04T17:21:28`. Note: daily Analytics rows settle through `2026-12-01` (48h Studio reporting lag for Dec 02–04 daily splits).

## 1. Key Actions Completed
1. **OAuth Restored**: `youtube_token.pickle` refreshed with all 4 scopes (`youtube.upload`, `youtube.readonly`, `yt-analytics.readonly`, `youtube.force-ssl`).
2. **Missing Debate Starter Comments Posted Live**: Scheduled `private` uploads had skipped `pinned_comment`, leaving all 3 recovery Shorts at `0` comments. Posted each JSON's exact `1 or 2` question live:
   - `AuLmbNFDKWY` → comment `UgwGASx6jRiEf6jMYtp4AaABAg`
   - `VolGphRpgBw` → comment `UgxNNwYgvcccdxEsU1l4AaABAg`
   - `r-2D288twJA` → comment `UgzX1IyECCrML6B6C_t4AaABAg`

## 2. Three-Phase Traffic & Stayed-to-Watch Comparison

| Phase | Period | Shorts Feed Views | Feed Engaged Views | Feed Stayed-to-Watch | Feed AVD / Ret% |
|---|---|---:|---:|---:|---:|
| **1. Peak** | Nov 14–19 | 10,038 | 4,146 | **41.3%** | 19s / 56.34% |
| **2. Slump** | Nov 20–26 | 479 | 117 | **24.4%** | 17s / 45.85% |
| **3. Recovery** | Nov 27–Dec 04 (settled) | 276 | 80 | **29.0%** | 16s / 49.04% |

- The Nov 20 collapse (4 uploads in one day) followed by twice-daily `Nov 21–25` uploads (reaching lows like `5.98%` retention on `4hlM4HsfQdU` and `8.3%` engaged / `13.8%` retention on `F3ZMOSSpKxM`) cut Shorts Feed testing down to `12–49` views/video.
- The Recovery Trio (`AuLmbNFDKWY` `135` data / `133` settled, `VolGphRpgBw` `95` data / `94` settled, `r-2D288twJA` `67` data / `52` settled) re-expanded initial seed impressions by **2.5x–6x** off the Nov 22–25 floor, **but failed to cross Wave 2 (`400–1,200+`) thresholds**.

## 3. Why Recovery Shorts Stalled: Curve & Root-Cause Comparison

| Metric / Feature | `#1` `tHOQcDc1oAM` (Nov 14) | `#2` `9tQkJNaepnw` (Nov 16) | `AuLmbNFDKWY` (Rec #1) | `VolGphRpgBw` (Rec #2) | `r-2D288twJA` (Rec #3) |
|---|---|---:|---:|---:|---:|
| **Duration (ISO / Audio)** | 31s | 33s / 32.35s | 34s / 33.54s | 34s / 33.34s | 36s / 34.66s |
| **Settled Views / Engaged** | 1,480 / 667 (**45.1%**) | 1,266 / 517 (**40.8%**) | 133 / 36 (**27.1%**) | 94 / 30 (**31.9%**) | 52 / 16 (**30.8%**) |
| **AVD / Avg Ret%** | **23s / 74.86%** | 17s / 54.32% | 17s / 50.84% | 17s / 50.85% | 14s / 41.56% |
| **Retention at `1%–13%` (`0–4.5s`)** | 125.0% → 120.5% | — | 116.7% → 108.3% | 113.3% → 113.3% | 112.5% → 106.2% |
| **Retention at `14%` (`~4.8s`) → `26%` (`~8.8s`)** | **119.8% → 94.0%** | — | **100.0% → 63.9%** | **100.0% → 56.7%** | **100.0% → 62.5%** |
| **Retention at `35%` (`~12s`) → `75%`** | **80.8% → 58.8%** | — | **44.4% → 27.8%** | **50.0% → 30.0%** | **37.5% → 18.8%** |
| **TTS Voice (`config.py`)** | `en-US-AndrewNeural` | `en-US-AndrewNeural` | `en-US-BrianMultilingualNeural` | `en-US-BrianMultilingualNeural` | `en-US-BrianMultilingualNeural` |
| **Section 1 Hook Length** | — | 18w (**5.45s / 16.8%**) | 22w (6.64s / 19.8%) | 21w (7.96s / 23.9%) | 21w (7.56s / 21.8%) |
| **Opening Asset (`#1`)** | — | AI Black Hole (`Pollinations`) | `section_01_broll01.mp4` | `section_01_broll01.mp4` | **`section_01_img01.jpg` (static!)** |

### Four Concrete Root Causes Identified
1. **The `4.8s–12s` (`14%–35%`) Backstory Bleed**: All 3 recovery Shorts held `106–113%` through `4.4s` (`13%`), then lost **37–44 percentage points by `8.8s` (`26%`)** and plunged to **`37.5–50.0%` by `11.9s` (`35%`)** — whereas `#1` `tHOQcDc1oAM` held **`94.0%` at `26%`** and **`80.8%` at `35%`**.
   - **Why**: All 3 recovery scripts switched from a punchy `S1` hook into an academic/historical `S2` lecture right around 5–7s (*"Astronomers spent decades searching ahead..."*, *"In December 2004 magnetar SGR 1806..."*, *"Tracking backward trajectories, astronomers proved..."*). Meanwhile `#2` `9tQkJNaepnw` (`1,266v`) ended its `S1` threat in `5.45s` (`18 words`) and immediately escalated physical danger (*"forged in the violent density of the Big Bang... pack the mass of Mount Everest"*).
2. **`BrianMultilingualNeural` Never Reverted to Peak Voice `AndrewNeural`**: Commit `d8f7e53` (Nov 20) explicitly restored `en-US-AndrewNeural` (`-5%` / `-3Hz`), then commit `fa5dbc9` (Nov 22) switched `config.py` to `en-US-BrianMultilingualNeural` (`-3%` / `-2Hz`) for the 10-Short batch and left it there for all 3 recovery Shorts. Peak `Nov 14–17` hits (`tHOQcDc1oAM`, `9tQkJNaepnw`, `bzY7Q6qm4ZA`, `ug5ZW7kUaC0`, `pJjdojYqsAY`) were all `AndrewNeural`.
3. **Static Photo Opening Hurt Recovery #3 (`r-2D288twJA`)**: Unlike `AuLmbNFDKWY` (`section_01_broll01.mp4`, `135v / 50.8%`) and `VolGphRpgBw` (`section_01_broll01.mp4`, `95v / 50.9%`), Recovery #3 had zero video B-roll in all 4 slots of Section 1 (`section_01_img01..04.jpg`) and dropped to `52` settled views / `41.56%` retention / `37.5%` at 35%.
4. **No Loop Payoff Bridge**: Peak winners used a 3-section structure ending in an open seamless loop (`"Comment your theory below, knowing that..."` → `"Right this second..."` on `9tQkJNaepnw`, helping push `tHOQcDc1oAM` to `125.0%` early watch and `58.3%` at `76%`), whereas Recovery 1–3 terminated cleanly on `"Drop 1 or 2"` (`16.7%–19.4%` at `100%`).

## 4. Next Production Spec Before Recovery #4
- Restore `VOICE_ID = "en-US-AndrewNeural"` (`-5%`, `-3Hz`) in `config.py`.
- Require **video B-roll (`section_01_broll01.mp4`) mandatory in Scene 1 Slot 1** (reject build if Section 1 has only `.jpg` stills).
- Enforce the **Winner 3-Beat Script Pattern**:
  - `S1`: `<= 16–18 words` (`<= 5.5s`), immediate `"you / right now"` physical threat/paradox.
  - `S2`: Zero calendar dates, zero `"astronomers spent decades..."` setup — instant visual escalation of consequences (`5.5s–26s`).
  - `S3`: `<= 10 words` loop-back bridge (`"...even worse than what happens when..."`) plus auto-posted owner starter comment once public.
- **External Manual Step Remaining for User**: Publish Google Cloud Console OAuth Consent Screen from *Testing* to *Production* so `youtube_token.pickle` stops expiring every 7 days.
