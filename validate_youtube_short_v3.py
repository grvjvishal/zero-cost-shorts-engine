#!/usr/bin/env python3
"""
Workflow Tamizha — YouTube Shorts & Instagram Reels Validator v3.0
Checks technical specs (1080x1920, 30fps, H.264, AAC 48kHz mono, <= 7.2 MB)
and integrated loudness (-14 LUFS +/- 2.5 dB).
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def run_ffprobe(mp4_path: str) -> dict:
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", mp4_path,
    ]
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def measure_lufs(mp4_path: str) -> float:
    cmd = [
        "ffmpeg", "-i", mp4_path,
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
        "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, text=True, capture_output=True)
    matches = re.findall(r'"input_i"\s*:\s*"([-0-9.]+)"', proc.stderr)
    return float(matches[-1]) if matches else -99.0


def validate(mp4_path: str, min_dur: float = 30.0, max_dur: float = 55.0, max_mb: float = 7.2) -> bool:
    p = Path(mp4_path)
    if not p.exists():
        print(f"FAIL: File not found: {mp4_path}")
        return False

    info = run_ffprobe(mp4_path)
    fmt = info.get("format", {})
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    checks = []
    size_mb = p.stat().st_size / (1024 * 1024)
    dur = float(fmt.get("duration", 0.0))

    checks.append(("File Size <= 7.2 MB", size_mb <= max_mb, f"{size_mb:.2f} MB"))
    checks.append(("Duration in range", min_dur <= dur <= max_dur, f"{dur:.2f}s (expected {min_dur}-{max_dur}s)"))

    if v_stream:
        w, h = int(v_stream.get("width", 0)), int(v_stream.get("height", 0))
        r_fps = v_stream.get("r_frame_rate", "0/1")
        num, den = map(int, r_fps.split("/"))
        fps = num / den if den else 0.0
        checks.append(("Resolution 1080x1920", (w, h) == (1080, 1920), f"{w}x{h}"))
        checks.append(("Codec H.264", v_stream.get("codec_name") == "h264", v_stream.get("codec_name")))
        checks.append(("FPS == 30", abs(fps - 30.0) < 0.5, f"{fps:.2f}"))
    else:
        checks.append(("Video stream present", False, "missing"))

    if a_stream:
        sr = int(a_stream.get("sample_rate", 0))
        ch = int(a_stream.get("channels", 0))
        checks.append(("Audio AAC", a_stream.get("codec_name") == "aac", a_stream.get("codec_name")))
        checks.append(("Audio 48kHz Mono", sr == 48000 and ch == 1, f"{sr} Hz, {ch} ch"))
    else:
        checks.append(("Audio stream present", False, "missing"))

    lufs = measure_lufs(mp4_path)
    checks.append(("Loudness ~ -14 LUFS", -16.5 <= lufs <= -11.5, f"{lufs:.1f} LUFS"))

    all_ok = True
    for name, ok, detail in checks:
        status = "PASS" if ok else "FAIL"
        if not ok:
            all_ok = False
        print(f"[{status}] {name}: {detail}")

    return all_ok


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate Workflow Tamizha v3 YouTube Short")
    parser.add_argument("mp4", help="Path to MP4 file")
    parser.add_argument("--min-dur", type=float, default=30.0)
    parser.add_argument("--max-dur", type=float, default=55.0)
    args = parser.parse_args()
    sys.exit(0 if validate(args.mp4, min_dur=args.min_dur, max_dur=args.max_dur) else 1)
