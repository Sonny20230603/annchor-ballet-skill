"""Standalone CLI for the AnnChor Ballet Movement Analysis Claude Code skill."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from analysis import HZ, LABELS, MODEL, analyze


def _resolve_model(explicit: str | None) -> Path:
    """Locate pose_landmarker_heavy.task from CLI flag, env var, or skill directory."""
    candidates = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    if os.environ.get("ANNCHOR_MODEL"):
        candidates.append(Path(os.environ["ANNCHOR_MODEL"]).expanduser())
    candidates += [
        MODEL,
        Path(__file__).resolve().parent / "pose_landmarker_heavy.task",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        "Could not locate pose_landmarker_heavy.task. "
        "Pass --model <path> or set ANNCHOR_MODEL."
    )


def _parse_youtube_id(url: str) -> str:
    """Validate and extract an 11-character YouTube video ID."""
    link = urlsplit(url.strip())
    if link.scheme not in ("http", "https"):
        raise ValueError("Enter a valid http(s) URL.")
    parts = link.path.strip("/").split("/")
    video_id = ""
    if link.hostname == "youtu.be":
        video_id = parts[0]
    elif link.hostname in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
        if parts == ["watch"]:
            video_id = parse_qs(link.query).get("v", [""])[0]
        elif len(parts) == 2 and parts[0] in ("shorts", "live", "embed"):
            video_id = parts[1]
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("Enter an individual YouTube video URL.")
    return video_id


def _download_youtube(video_id: str, folder: Path) -> Path:
    """Download a completed YouTube video to a temporary MP4 file via yt-dlp."""
    from yt_dlp import YoutubeDL

    target = folder / f"YouTube_{video_id}.mp4"
    options = {
        "outtmpl": str(target),
        "noplaylist": True,
        "socket_timeout": 20,
        "js_runtimes": {"node": {}},
        "quiet": True,
        "retries": 2,
        "format": (
            "bestvideo[ext=mp4][vcodec^=avc1][height<=1080]+bestaudio[ext=m4a]"
            "/best[ext=mp4][vcodec^=avc1]/bestvideo[ext=mp4][vcodec^=avc1]"
        ),
        "merge_output_format": "mp4",
        "match_filter": lambda info, *, incomplete=False: (
            "Wait until the live stream has ended." if info.get("is_live") else None
        ),
    }
    with YoutubeDL(options) as downloader:
        downloader.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=True)
    if not target.is_file():
        raise ValueError("Only completed videos are supported.")
    return target


def _aggregate_segments(rows: list[dict], hz: int) -> tuple[float, list[dict]]:
    """Group consecutive frame predictions with the same label into timeline segments."""
    segments: list[dict] = []
    duration = 0.0
    for row in rows:
        duration = max(duration, float(row["duration"]), float(row["time"]))
        dist = row.get("distance")
        if row.get("change") or not segments:
            segments.append(
                {
                    "start": float(row["time"]),
                    "end": float(row["time"]),
                    "label": row["label"],
                    "frames": 1,
                    "distances": [dist] if dist is not None else [],
                }
            )
        else:
            seg = segments[-1]
            seg["frames"] += 1
            if dist is not None:
                seg["distances"].append(dist)
        segments[-1]["end"] = round(min(duration, float(row["time"]) + 1.0 / hz), 3)

    cleaned = []
    for seg in segments:
        dists = seg.pop("distances")
        seg["duration"] = round(max(0.0, seg["end"] - seg["start"]), 3)
        seg["min_distance"] = round(min(dists), 3) if dists else None
        seg["avg_distance"] = round(sum(dists) / len(dists), 3) if dists else None
        cleaned.append(seg)
    return round(duration, 3), cleaned


def _format_stamp(seconds: float) -> str:
    minutes = int(seconds // 60)
    rem = seconds % 60
    return f"{minutes}:{rem:04.1f}"


def _render_summary(source: str, duration: float, confidence: float, segments: list[dict]) -> str:
    non_matches = {"Pose unavailable", "Collecting poses", "No matching reference"}
    counts: dict[str, float] = {}
    for seg in segments:
        if seg["label"] not in non_matches:
            counts[seg["label"]] = round(counts.get(seg["label"], 0.0) + seg["duration"], 2)

    lines = [
        f"Source: {source}",
        f"Duration: {_format_stamp(duration)} ({duration:.2f}s) | Confidence: {confidence:.1f}",
        "",
    ]
    if counts:
        lines.append("Detected movement totals (seconds):")
        for label, secs in sorted(counts.items(), key=lambda kv: -kv[1]):
            lines.append(f"- {label}: {secs:.2f}s")
        lines.append("")

    lines.extend([
        "| Start | End | Duration (s) | Movement candidate | Min distance |",
        "|---|---|---|---|---|",
    ])
    for seg in segments:
        dist = f"{seg['min_distance']:.3f}" if seg["min_distance"] is not None else "-"
        lines.append(
            f"| {_format_stamp(seg['start'])} | {_format_stamp(seg['end'])} "
            f"| {seg['duration']:.2f} | {seg['label']} | {dist} |"
        )
    return "\n".join(lines) + "\n"


LANDMARK_NAMES = (
    'nose left_eye_inner left_eye left_eye_outer right_eye_inner right_eye '
    'right_eye_outer left_ear right_ear mouth_left mouth_right left_shoulder '
    'right_shoulder left_elbow right_elbow left_wrist right_wrist left_pinky '
    'right_pinky left_index right_index left_thumb right_thumb left_hip '
    'right_hip left_knee right_knee left_ankle right_ankle left_heel '
    'right_heel left_foot_index right_foot_index '
).split()


def _render_csv(segments: list[dict], rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    columns = [f"{name}_{field}" for name in LANDMARK_NAMES for field in ("x", "y", "visibility")]
    samples = iter(rows)
    writer.writerow(["Start (s)", "End (s)", "Duration (s)", "Movement candidate", "Min distance", "Sample time (s)", *columns])
    for seg in segments:
        metadata = [
            f"{seg['start']:.3f}",
            f"{seg['end']:.3f}",
            f"{seg['duration']:.3f}",
            seg["label"],
            f"{seg['min_distance']:.3f}" if seg["min_distance"] is not None else "",
        ]
        for _ in range(seg["frames"]):
            sample = next(samples)
            values = [value for point in sample["landmarks"] for value in point]
            if not values:
                values = [""] * len(columns)
            writer.writerow([*metadata, f"{sample['time']:.3f}", *values])
    return buf.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze ballet movements in a video or YouTube URL.")
    parser.add_argument("target", nargs="?", help="Local video path or YouTube URL")
    parser.add_argument("--confidence", type=float, default=0.5, help="Detection threshold 0.1..0.9 (default: 0.5)")
    parser.add_argument("--format", choices=("summary", "csv", "json"), default="summary", help="Output format")
    parser.add_argument("--out", help="Optional output file path")
    parser.add_argument("--model", help="Path to pose_landmarker_heavy.task")
    parser.add_argument("--include-landmarks", action="store_true", help="Include 33-point landmarks in JSON output")
    parser.add_argument("--classes", action="store_true", help="Print the 11 supported ballet classes and exit")
    args = parser.parse_args()

    if args.classes:
        for i, label in enumerate(LABELS, 1):
            print(f"{i}. {label}")
        return 0

    if not args.target:
        parser.error("target is required unless --classes is specified")

    confidence = round(args.confidence, 1)
    if confidence not in {i / 10 for i in range(1, 10)}:
        parser.error("--confidence must be between 0.1 and 0.9 in steps of 0.1")

    model_path = _resolve_model(args.model)
    is_url = args.target.startswith(("http://", "https://"))

    with tempfile.TemporaryDirectory() as tmpdir:
        if is_url:
            video_id = _parse_youtube_id(args.target)
            video_path = _download_youtube(video_id, Path(tmpdir))
        else:
            video_path = Path(args.target).expanduser().resolve()
            if not video_path.is_file():
                raise FileNotFoundError(f"Video file not found: {video_path}")

        rows = list(analyze(video_path, model=model_path, confidence=confidence))

    duration, segments = _aggregate_segments(rows, HZ)

    if args.format == "summary":
        output = _render_summary(args.target, duration, confidence, segments)
    elif args.format == "csv":
        output = _render_csv(segments, rows)
    else:
        payload = {
            "source": args.target,
            "duration": duration,
            "confidence": confidence,
            "labels": LABELS,
            "segments": segments,
        }
        if args.include_landmarks:
            payload["frames"] = rows
        output = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    if args.out:
        out_path = Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        encoding = "utf-8-sig" if args.format == "csv" else "utf-8"
        out_path.write_text(output, encoding=encoding)
        print(f"Wrote {out_path}", file=sys.stderr)
    else:
        sys.stdout.buffer.write(output.encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
