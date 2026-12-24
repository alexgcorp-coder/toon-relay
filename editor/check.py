"""Tests a finished film with numbers: freezes, dangerous flashes, loudness, length. It cannot judge if the film is good."""
import json
import math
import re
from pathlib import Path

import numpy as np

from .film import die, run
from .voices import LOUDNESS, loudness


def flashes(light, fps):
    """Light of every spot in every frame (0 to 1) -> how much of the picture flashes more than 3 times in one second, and when."""
    high, low, way = light[0].copy(), light[0].copy(), np.zeros(light[0].shape)
    ups, downs = np.zeros((2, *light.shape), int)
    for i, now in enumerate(light):
        up = (now - low >= .1) & (low < .8) & (way <= 0)
        down = (high - now >= .1) & (now < .8) & (way >= 0)
        way = np.where(up, 1, np.where(down, -1, way))
        high = np.where(up | down, now, np.maximum(high, now))
        low = np.where(up | down, now, np.minimum(low, now))
        ups[i], downs[i] = up, down
    total = [np.concatenate([np.zeros((1, *x.shape[1:]), int), np.cumsum(x, 0)]) for x in (ups, downs)]
    second = min(fps, len(light))
    pairs = np.minimum(*(x[second:] - x[:-second] for x in total))
    share = (pairs > 3).reshape(len(pairs), -1).mean(1)
    return float(share.max()), float(share.argmax() / fps)


def check(path, expected=None):
    """Prints what was measured. True if nothing is wrong."""
    if not Path(path).is_file():
        die(f"file not found: {path}")
    streams = json.loads(run("ffprobe", "-v", "error", "-count_packets", "-show_streams", "-of", "json", path).stdout)["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"), None) or die(f"no video in {path}")
    top, bottom = map(int, video["r_frame_rate"].split("/"))
    fps, count = round(top / bottom), int(video["nb_read_packets"])
    print(f"{path}: {video['width']}x{video['height']}, {fps} frames a second, {count / fps:.1f} s")
    bad = []
    if expected and count != expected:
        bad.append(f"{count} frames, expected {expected}")
    seen = run("ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:v:0", "-vf",
               "scale=270:-2,freezedetect=n=0.0006:d=0.5,blackdetect=d=0.3:pix_th=0.06", "-f", "null", "-").stderr.decode(errors="replace")
    bad += [f"the picture stands still at {float(t):.1f} s" for t in re.findall(r"freeze_start: ([\d.]+)", seen)]
    for start, length in re.findall(r"black_start:([\d.]+).*?black_duration:([\d.]+)", seen):
        print(f"black at {float(start):.1f} s for {float(length):.1f} s (fine if you planned it)")
    raw = run("ffmpeg", "-v", "error", "-i", path, "-map", "0:v:0", "-vf", "scale=32:32", "-f", "rawvideo", "-pix_fmt", "rgb24", "-").stdout
    share, when = flashes((np.frombuffer(raw, "uint8").reshape(-1, 32, 32, 3) / 255) ** 2.2 @ [.2126, .7152, .0722], fps)
    if share > .25:
        bad.append(f"it flashes more than 3 times a second at {when:.1f} s: dangerous for people with photosensitive epilepsy")
    if any(s["codec_type"] == "audio" for s in streams):
        level, peak = loudness(path)
        print(f"loudness {level} LUFS, loudest peak {peak} dB")
        if level > -60 and abs(level - LOUDNESS) > 1.5:
            bad.append(f"loudness is {level} LUFS, it should be about {LOUDNESS}")
        if peak > -.5:
            bad.append(f"the loudest peak is {peak} dB, it should stay under -0.5")
    else:
        bad.append("no sound")
    sheet, each = Path(path).with_suffix(".sheet.jpg"), max(1, math.ceil(count / fps / 60))
    rows = math.ceil(math.ceil(count / fps / each) / 10)
    run("ffmpeg", "-v", "error", "-y", "-i", path, "-vf", f"fps=1/{each},scale=180:-2,tile=10x{rows}:padding=4", "-frames:v", 1, "-update", 1, sheet)
    print(f"one picture every {each} s: {sheet}")
    print("\n".join(f"PROBLEM: {b}" for b in bad) or "all measurements are fine")
    return not bad
