# Channel Audit: Post-Recovery Performance Analysis (Dec 04, 2026)

- **Date**: 2026-12-04 (15:31 IST)
- **Channel**: `@baerozgaarmard` (`96` subscribers)
- **Telemetry Note**: YouTube OAuth `youtube_token.pickle` expired (`invalid_grant`, 7-day Testing expiration), so this audit reflects live public YouTube watch-page and Shorts-shelf figures as of `Fri, 04 Dec 2026 10:00:11 GMT`. Studio retention curves require OAuth re-authentication.

## 1. Three-Phase Channel Comparison

| Phase | Period | Shorts | Avg Views / Short | Range | Total Likes | Total Comments |
|---|---|---:|---:|---:|---:|---:|
| **1. Pre-Throttle Peak** | Nov 14–17 | Top winners (`tHOQcDc1oAM`, `9tQkJNaepnw`, `bzY7Q6qm4ZA`, `pJjdojYqsAY`) | **~1,150** | 790 – 1,400+ | 85 | — |
| **2. Post-Flood Freeze** | Nov 21–25 | 9 Shorts (`oj3CFAQADy8` – `F3ZMOSSpKxM`) | **21.0** *(median 14)* | 5 – 49 | 3 | 0 |
| **3. Recovery Trio (Fixed B-roll + 34–35s + 48h spacing)** | Nov 27 – Dec 01 | 3 Shorts (`AuLmbNFDKWY`, `VolGphRpgBw`, `r-2D288twJA`) | **99.0** *(median 95)* | 67 – 135 | 5 | 0 |

## 2. Recovery Trio Breakdown (`Nov 27 – Dec 01`)
1. **`AuLmbNFDKWY`** (Nov 27, 34s) — *Something Empty Is Shoving You At 1.4 Million MPH 🌌*: **135 views**, 2 likes, 0 comments.
2. **`VolGphRpgBw`** (Nov 29, 34s) — *A Starquake Hit Earth From 50,000 Light-Years Away ⚡*: **95 views**, 2 likes, 0 comments.
3. **`r-2D288twJA`** (Dec 01, 35s) — *A Dead Star Entered Our Solar System 70,000 Years Ago ☄️*: **67 views** (Shorts shelf), 1 like, 0 comments.

## 3. Diagnostic Findings & Next Actions
- **What Worked**: Removing 14 queued uploads, switching to 34–35s cuts, and adding multi-source keyless motion B-roll produced an immediate **4.7x average rebound** (`21.0` → `99.0` views/Short; **6.8x median**, and **3/3** outperformed every Nov 21–25 Short), ticking subscribers from `95` to `96`.
- **Remaining Bottlenecks**:
  1. **Still Below Seed Bracket (~100 vs ~1,000)**: Distribution improved 5x off the floor (`5–49` → `67–135`) and slid across the 3 drops (`135` → `95` → `67`), indicating Shorts Feed trust is only partially restored.
  2. **0 Comments Across All 3 Drops**: Scheduled `private` uploads skipped `pinned_comment`, leaving empty comment sections despite spoken `"Drop 1 or 2"` CTAs.
  3. **7-Day OAuth Expiry (`invalid_grant`)**: Refreshing OAuth (and publishing the Google Cloud Console app from *Testing* to *Production*) is required to inspect exact Studio retention/swipe-away % on these 3 Shorts, post live pinned comments, and upload next drops.
