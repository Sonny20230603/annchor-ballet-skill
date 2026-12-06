---
name: annchor-ballet
description: >-
  Analyze ballet videos or YouTube links using MediaPipe Pose Landmarker and
  UJAnnChor reference descriptors to extract timestamped movement candidates
  across 11 ballet classes and export Markdown, CSV, or JSON timelines. Use when
  the user asks to analyze ballet movements, classify dance clips, or extract
  pose timelines from video.
---

# AnnChor Ballet Movement Analysis

Analyze ballet performances from local video files or YouTube URLs using MediaPipe Pose Landmarker Heavy and UJAnnChor reference descriptors (`12 Hz` sampling, 3-6 frame sliding window, left-right mirror invariant).

## Setup

Install Python dependencies once (Python 3.10+ / 3.14 recommended; for YouTube URLs, `ffmpeg` and `node` 22+ should be on `PATH`):

```bash
pip install -r requirements.txt
```

## Quick Start

Analyze a local video and print a Markdown timeline summary:

```bash
python scripts/analyze_ballet.py "path/to/video.mp4"
```

Analyze a YouTube video and export CSV:

```bash
python scripts/analyze_ballet.py "https://youtu.be/VIDEO_ID" --confidence 0.5 --format csv --out movements.csv
```

Export structured JSON (add `--include-landmarks` only if per-frame 33-point coordinates are needed):

```bash
python scripts/analyze_ballet.py "path/to/video.mp4" --format json --out timeline.json
```

List the 11 supported ballet classes without running inference:

```bash
python scripts/analyze_ballet.py --classes
```

## Parameters

| Flag | Default | Notes |
|---|---|---|
| `target` | — | Local video path (`.mp4`, `.mov`, `.webm`, `.mkv`, `.avi`, etc.) or YouTube URL |
| `--confidence` | `0.5` | MediaPipe detection threshold: `0.1` to `0.9` in steps of `0.1` |
| `--format` | `summary` | `summary` (Markdown table), `csv`, or `json` |
| `--out` | stdout | Write output to a file path instead of stdout |
| `--model` | `models/pose_landmarker_heavy.task` | Override path to `pose_landmarker_heavy.task` (or set `ANNCHOR_MODEL`) |
| `--include-landmarks` | off | Include raw 33-joint `(x, y, visibility)` per frame in `json` output |

## Supported Movement Classes (11)

1. `Extension derrière`
2. `Courus`
3. `Échappés`
4. `Cabriole devant`
5. `Grand jeté`
6. `Pirouette`
7. `Sissonne fermée`
8. `Extension seconde`
9. `Tour en l’air`
10. `Cabriole derrière`
11. `Waltz step / Balancé`

Non-matching states returned by the analyzer:
- `Pose unavailable`: fewer than 9 of 12 key joints visible at `>= 0.5` visibility
- `Collecting poses`: fewer than 3 consecutive valid pose frames in the sliding window
- `No matching reference`: minimum L1 descriptor distance is `>= 0.34`

## Attribution & License

- Reference descriptors (`scripts/reference.npz`) are derived from the 11 reference clips in [UJAnnChor](https://github.com/dvanderhaar/UJAnnChor), distributed under **CC BY-NC-SA 4.0** (non-commercial, share-alike).
- Pose estimation uses Google [MediaPipe Pose Landmarker Heavy](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker).
