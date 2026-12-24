"""The voice editor: finds every line in its recording, times the film, and mixes voices, effects and music."""
import difflib
import json
import math
import os
import re
import shutil
import tempfile
from pathlib import Path

import numpy as np

from .film import SOUNDS, die, find, fresh, run, takes

RATE = 48000              # samples a second
VOICE = 10 ** (-16 / 20)  # every line gets this loudness before the final mix
LOUDNESS = -14            # LUFS of the finished film, the level YouTube plays at
GAP = .35                 # seconds of quiet between two lines
EARS = Path.home() / ".cache/toon-relay"  # a whisper.cpp model lives here: ggml-base.en.bin or another one


def audio(path, channels=1, skip=0, length=None):
    """Sound as numbers from -1 to 1, one row per sample."""
    cut = ["-ss", skip] + (["-t", length] if length else [])
    raw = run("ffmpeg", "-v", "error", *cut, "-i", path, "-ac", channels, "-ar", RATE, "-f", "f32le", "-").stdout
    return np.frombuffer(raw, "<f4").reshape(-1, channels).astype(float)


def rms(a, length=RATE // 100):
    """Loudness, one number for every 10 ms."""
    a = a[:len(a) // length * length].reshape(-1, length)
    return np.sqrt((a ** 2).mean(1))


def active(a):
    """Loudness of the parts where something is heard."""
    r = rms(a if a.ndim == 1 else a.mean(1))
    return math.sqrt((r[r > r.max() * .08] ** 2).mean()) if len(r) and r.max() > 0 else 0


def smooth(a, length):
    total = np.cumsum(np.pad(a, (length // 2 + 1, length - length // 2 - 1), mode="edge"))
    return (total[length:] - total[:-length]) / length


def hear(path, keep):
    """Every word in a recording as [word, moment], heard by whisper.cpp on this computer. None if it is not set up."""
    ears = os.environ.get("WHISPER_MODEL") or next(iter(sorted(EARS.glob("ggml-*.bin"))), None)
    if not ears or not shutil.which("whisper-cli"):
        return None
    if fresh(keep, path):
        return json.loads(keep.read_text(encoding="utf-8"))
    model = re.sub(r"-q\d.*", "", Path(ears).stem.removeprefix("ggml-")).replace("-", ".")
    with tempfile.TemporaryDirectory() as folder:
        run("ffmpeg", "-v", "error", "-i", path, "-ar", 16000, "-ac", 1, f"{folder}/a.wav")
        run("whisper-cli", "-m", ears, "-l", "en" if model.endswith(".en") else "auto", "-f", f"{folder}/a.wav",
            "-ml", 1, "-sow", "-np", "-ojf", "-of", f"{folder}/a", "-dtw", model, "-nfa")
        found = json.loads(Path(folder, "a.json").read_text(encoding="utf-8", errors="replace"))["transcription"]
    words = [[w["text"].strip(), w["tokens"][0]["t_dtw"] / 100] for w in found if plain(w["text"])]
    keep.parent.mkdir(parents=True, exist_ok=True)
    keep.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    return words


def plain(word):
    return re.sub(r"[^\w]", "", word.lower())


def pair(script, heard):
    """For every word of the script the place of the same (or a similar) word in the recording, or None. Extra words are skipped."""
    alike = [[difflib.SequenceMatcher(None, s, h).ratio() for h in heard] for s in script]
    best = np.zeros((len(script) + 1, len(heard) + 1))
    for i in range(1, len(script) + 1):
        for j in range(1, len(heard) + 1):
            best[i, j] = max(best[i - 1, j], best[i, j - 1], best[i - 1, j - 1] + alike[i - 1][j - 1] - .45)
    places, i, j = [None] * len(script), len(script), len(heard)
    while i and j:
        if best[i, j] == best[i - 1, j]:
            i -= 1
        elif best[i, j] == best[i, j - 1]:
            j -= 1
        else:
            i, j = i - 1, j - 1
            places[i] = j
    return places


def places(script, heard):
    """For every line, for every word of it: where that word was heard, or None."""
    found = iter(pair([w for line in script for w in line], heard))
    place = [[next(found) for _ in line] for line in script]
    for n, line in enumerate(script):
        if sum(p is not None for p in place[n]) * 2 >= len(line):
            continue
        # not where it should be: perhaps it was recorded in another order, or again at the end
        place[n] = [None] * len(line)
        used = {p for other in place for p in other}
        spots = [(difflib.SequenceMatcher(None, " ".join(line), " ".join(heard[i:i + size])).ratio(), i, size)
                 for size in range(max(1, len(line) - 1), len(line) + 2) for i in range(len(heard) - size + 1)
                 if used.isdisjoint(range(i, i + size))]
        score, i, size = max(spots, default=(0, 0, 0))
        if score > .6:
            place[n][0], place[n][-1] = i, i + size - 1
    return place


def match(a, spoken, words):
    """Finds the lines of a take by their words and cuts in the quiet next to them. Words that are not in the script are left out."""
    place = places([[plain(w) for w in line["say"].replace("|", " ").split() if plain(w)] for line in spoken], [plain(w) for w, _ in words])
    moment = [t for _, t in words]
    r = rms(a)
    edges = np.flatnonzero(np.diff(np.concatenate([[1], r >= r.max() * .04, [1]]).astype(int)))
    pauses = [(p / 100, q / 100) for p, q in zip(edges[::2], edges[1::2]) if q - p >= 15 or p == 0 or q == len(r)]

    def pause(start, end, first):
        """The first or the last pause between two moments. If there is none: the softest moment."""
        inside = [(max(p, start), min(q, end)) for p, q in pauses if min(q, end) - max(p, start) > .05]
        while first and len(inside) > 1 and inside[0][1] - inside[0][0] < .35 and inside[1][0] - inside[0][1] < .25:
            inside.pop(0)  # a tiny sound right after a word is its last letter, like the p of "soup"
        if inside:
            return inside[0 if first else -1]
        i = round(start * 100)
        softest = (i + r[i:max(i + 1, round(end * 100))].argmin()) / 100
        return softest, softest

    for n, line in enumerate(spoken):
        if "cut" in line:
            continue
        got = sorted(p for p in place[n] if p is not None)
        others = [p for m, other in enumerate(place) if m != n for p in other if p is not None]
        # the first or last sound of a line may be one that cannot be written down ("Bzzz", a gasp): then it reaches to its neighbour
        first, last = bool(got) and place[n][0] is not None, bool(got) and place[n][-1] is not None
        if got:
            before = got[0] - 1 if first else max((p for p in others if p < got[0]), default=-1)
            after = got[-1] + 1 if last else min((p for p in others if p > got[-1]), default=len(words))
        else:
            before = max((p for other in place[:n] for p in other if p is not None), default=-1)
            after = min((p for p in others if p > before), default=len(words))
        begin, end = moment[before] if before >= 0 else 0, moment[after] if after < len(words) else len(r) / 100
        start = pause(begin, moment[got[0]] if first else end, first=not first) if first or before >= 0 else (0, 0)
        stop = pause(moment[got[-1]] if last else begin, end, first=last) if last or after < len(words) else (end, end)
        cut = [round(float(max(start[0], start[1] - .12)), 2), round(float(min(stop[1], stop[0] + .35)), 2)]
        if r[round(cut[0] * 100):round(cut[1] * 100)].max(initial=0) >= r.max() * .04:
            line["cut"] = cut
            line["heard"] = " ".join(w for w, t in words if cut[0] < t < cut[1])


def trim(a, level):
    """No silence round the line, soft edges, always equally loud."""
    loud = np.flatnonzero(np.abs(a) > .02 * np.abs(a).max())
    a = a[max(0, loud[0] - 480):loud[-1] + 2400].copy()
    a[:240] *= np.linspace(0, 1, 240)
    a[-1200:] *= np.linspace(1, 0, 1200)
    return a * VOICE / active(a) * 10 ** (level / 20)


def cut(film):
    """Gives every line its sound. A "cut": [start, end] in the film file wins over the automatic match."""
    for take, spoken in takes(film).items():
        whole = audio(find(film, "voices", take, SOUNDS))[:, 0]
        if not len(whole) or np.abs(whole).max() < .001:
            die(f"take {take} is silent")
        if any("cut" not in line for line in spoken):
            words = hear(find(film, "voices", take, SOUNDS), film["build"] / "heard" / f"{take}.json")
            match(whole, spoken, words or [])
            lost = [line["say"] for line in spoken if "cut" not in line]
            if lost:
                die((f"these lines were not found in take {take}:" if words else f"whisper.cpp is not set up, so take {take} cannot be cut by its words:")
                    + "".join(f'\n  "{say}"' for say in lost)
                    + '\nRecord them again, or give each one its place by hand: "cut": [start, end] in seconds')
        for line in spoken:
            start, end = (round(t * RATE) for t in line["cut"])
            if not np.abs(whole[start:end]).max(initial=0) > .001:
                die(f'nothing is heard in take {take} at {line["cut"]} ("{line["say"]}")')
            line["sound"] = trim(whole[start:end], line.get("level", 0))


def pieces(text, longest=38):
    """Long captions are shown in parts, broken near the middle, best after a comma or a full stop. A | in the text sets a break by hand."""
    if "|" in text:
        return [piece for part in text.split("|") for piece in pieces(part, longest)]
    text = text.strip()
    breaks = [i for i, c in enumerate(text) if c == " "]
    if len(text) <= longest or not breaks:
        return [text] if text else []
    at = min(breaks, key=lambda i: abs(i - len(text) / 2) - (8 if text[i - 1] in ".,;:!?…" else 0))
    return pieces(text[:at], longest) + pieces(text[at:], longest)


def timeline(film):
    """When everything happens. A scene is as long as its lines need, or as long as "seconds" says."""
    first = 0
    for number, scene in enumerate(film["scenes"], 1):
        t = 0
        for line in scene["lines"]:
            line["start"] = line.get("at", t + GAP + line.get("pause", 0))
            if line["start"] < t:
                die(f'scene {number}: "{line["say"]}" starts before the line in front of it has ended')
            t = line["end"] = line["start"] + len(line["sound"]) / RATE
            parts = pieces(line["say"])
            ends = np.cumsum([0] + [len(p) + 4 for p in parts])
            times = line["start"] + ends / ends[-1] * (t - line["start"])
            line["shown"] = list(zip(parts, times, times[1:]))
        seconds = scene.get("seconds") or (t + .6 if scene["lines"] else 0)
        if not seconds:
            die(f'scene {number} has no lines, so it needs "seconds"')
        if seconds < t:
            die(f"scene {number} is {seconds} s long, but its lines need {t:.1f} s")
        for line, after in zip(scene["lines"], [*(other["start"] for other in scene["lines"][1:]), seconds]):
            text, start, end = line["shown"][-1]
            line["shown"][-1] = text, start, max(end, min(start + 1, after))  # nobody can read a caption that is gone after half a second
        scene["first"], scene["frames"] = first, round(seconds * film["fps"])
        first += scene["frames"]
    film["frames"] = first


def mix(film):
    """The whole sound of the film. Music and effects step back while somebody speaks."""
    fps = film["fps"]
    length = round(film["frames"] / fps * RATE)
    speech, effects, music = np.zeros((3, length, 2))
    talking = np.zeros(length)

    def add(track, a, seconds):
        at = round(seconds * RATE)
        a = a[:max(0, length - at)]
        track[at:at + len(a)] += a

    for scene in film["scenes"]:
        begin = scene["first"] / fps
        for line in scene["lines"]:
            add(speech, line["sound"][:, None], begin + line["start"])
            talking[max(0, round((begin + line["start"] - .2) * RATE)):round((begin + line["end"] + .2) * RATE)] = 1
        for sound in scene.get("sounds", []):
            path = find(film, "sounds", sound["name"], SOUNDS) or die(f'file not found: sounds/{sound["name"]}.wav')
            a = audio(path, 2)
            add(effects, a * VOICE / (active(a) or 1) * 10 ** (sound.get("level", -8) / 20), begin + sound.get("at", 0))
    for track in film["music"]:
        first, last = (film["scenes"][n - 1] for n in track["scenes"])
        begin, end = first["first"] / fps, (last["first"] + last["frames"]) / fps
        a = audio(find(film, "music", track["name"], SOUNDS), 2, track.get("skip", 0), end - begin)
        if len(a) < (end - begin - .5) * RATE:
            print(f"note: music {track['name']} ends {end - begin - len(a) / RATE:.1f} s before scene {track['scenes'][1]} does")
        a = a * VOICE / (active(a) or 1) * 10 ** (track.get("level", -14) / 20)
        fade = min(len(a) // 2, round(1.2 * RATE))
        a[:fade] *= np.linspace(0, 1, fade)[:, None]
        a[len(a) - fade:] *= np.linspace(1, 0, fade)[:, None]
        add(music, a, begin)
    talking = np.clip(smooth(talking, round(.6 * RATE)) * 1.1, 0, 1)[:, None]
    behind = music * 10 ** (-8 * talking / 20) + effects * 10 ** (-5 * talking / 20)
    for number, scene in enumerate(film["scenes"], 1):
        for line in scene["lines"]:
            a, b = (round((scene["first"] / fps + line[k]) * RATE) for k in ("start", "end"))
            over = 20 * math.log10(active(speech[a:b]) / (math.sqrt((behind[a:b] ** 2).mean()) + 1e-9))
            if over < 12:
                print(f'note: scene {number}, "{line["say"]}" is only {over:.0f} dB louder than the music and effects')
    out = film["build"] / "sound.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    data, gain = (speech + behind).astype("<f4").tobytes(), 0
    for _ in range(3):  # the limiter changes the loudness a little, so go closer in steps
        run("ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", RATE, "-ac", 2, "-i", "-", "-af",
            f"volume={gain}dB,alimiter=limit=0.79:attack=3:release=80:level=false", "-ar", RATE, out, data=data)
        now = loudness(out)[0]
        if now < -60:  # a silent film stays silent
            break
        gain = round(gain + LOUDNESS - now, 2)
    return out


def loudness(path):
    """Loudness (LUFS) and loudest peak (dB) of a file."""
    text = run("ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a:0", "-af", "ebur128=peak=true",
               "-f", "null", "-").stderr.decode(errors="replace")
    text = text[text.rindex("Summary:"):]
    return tuple(float(re.search(label + r":\s+(-?[\d.]+|-inf)", text)[1]) for label in ("I", "Peak"))


def subtitles(film):
    """The captions as a file, for YouTube and for translations."""
    def clock(t):
        return f"{int(t // 3600):02}:{int(t // 60 % 60):02}:{int(t % 60):02},{int(t % 1 * 1000):03}"
    shown = [(s["first"] / film["fps"] + a, s["first"] / film["fps"] + b, text)
             for s in film["scenes"] for line in s["lines"] for text, a, b in line["shown"]]
    path = film["build"] / "captions.srt"
    path.write_text("\n".join(f"{i}\n{clock(a)} --> {clock(b)}\n{text}\n" for i, (a, b, text) in enumerate(shown, 1)), encoding="utf-8")
    return path


def make(film):
    """Everything about the sound, in the right order. Returns the mixed file."""
    cut(film)
    timeline(film)
    out = mix(film)
    run("ffmpeg", "-v", "error", "-y", "-i", out, "-b:a", "160k", out.with_suffix(".mp3"))  # small enough to send to somebody
    subtitles(film)
    return out


def table(film):
    """Every line: its time in the film, its place in the take, and what the speech checker heard if that is something else."""
    rows = []
    for number, scene in enumerate(film["scenes"], 1):
        for line in scene["lines"]:
            say, heard = line["say"].replace("|", " "), line.get("heard")
            same = heard is None or difflib.SequenceMatcher(None, plain(say), plain(heard)).ratio() > .8
            rows.append([number, scene["first"] / film["fps"] + line["start"], line["who"], say, line["take"], line["cut"], None if same else heard])
    return rows
