"""The video editor: decides what every frame looks like, lets a hidden browser paint it, and joins the scenes into a film."""
import base64
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue

import numpy as np
from PIL import Image, ImageDraw

from .film import PICTURES, die, find, run
from .pictures import between
from .voices import RATE, VOICE, rms

PLAYER = Path(__file__).with_name("player.html")
STEPS = 7  # pictures drawn between two poses


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


# --- movement ----------------------------------------------------------------

def place(spot, faces, zoom):
    """A camera place: [x, y, zoom], or the name of somebody in the painting."""
    if not isinstance(spot, str):
        return spot
    head = next((f["head"] for f in faces if f["who"] == spot and "head" in f), None)
    if not head:
        die(f'the camera cannot find "{spot}": no open mouth is known for them in this painting')
    return [head[0], head[1] + head[3] * .45, zoom]


def drawings(film, scene, info):
    """The pictures of a scene, the depth of each of them, and which one is shown in every frame."""
    files, depths, shown, pose = [info["base"]], [info["depth"]["rest"]], [0] * scene["frames"], "rest"
    for move in sorted(scene["moves"], key=lambda m: m.get("at", 0)):
        first, name = round(move.get("at", 0) * film["fps"]), scene["picture"]
        goal = info["base"] if move["pose"] == "rest" else find(film, "pictures", f"{name}-{move['pose']}", PICTURES)
        steps = between(film, name, pose, move["pose"], STEPS) if first and move["pose"] != pose else []
        for i, file in enumerate([*steps, goal]):
            if file not in files:
                files.append(file)
                depths.append(info["depth"][move["pose"]])
            shown[first + i:] = [files.index(file)] * max(0, scene["frames"] - first - i)
        pose = move["pose"]
    return files, depths, shown


def frames(film, number, info):
    """The files of a scene and the state of each of its frames. The page in player.html paints exactly what stands here."""
    scene, fps, faces = film["scenes"][number], film["fps"], info["faces"]
    look, count = film["pictures"][scene["picture"]], scene["frames"]
    files, depths, shown = drawings(film, scene, info)
    a = place(scene.get("from", [.5, .5, 1.04]), faces, 1.6)
    b = place(scene.get("to", [a[0], a[1], a[2] * 1.12]), faces, 1.8)
    # nothing here may depend on the scenes in front, or they would all be drawn again after every small change
    dice, blinks = random.Random(scene["picture"] + " ".join(line["say"] for line in scene["lines"])), []
    side = dice.choice((-.012, .012))
    for _ in faces:  # everybody blinks in their own time
        t, times = dice.uniform(.6, 2), []
        while t < count / fps - .2:
            times.append(t)
            t += dice.uniform(1.8, 4.2)
        blinks.append(times)
    speech = [np.convolve(np.clip((rms(line["sound"], RATE // fps) / VOICE - .1) / 1.2, 0, 1) ** .7, [.2, .6, .2], "same")
              for line in scene["lines"]]
    states, top = [], scene.get("captions") == "top"
    for f in range(count):
        t, k = f / fps, ease(f / max(1, count - 1))
        x, y, zoom = (p + (q - p) * k for p, q in zip(a, b))
        edge = .5 / zoom + .006  # never look past the edge of the painting
        x, y = (min(1 - edge, max(edge, v)) if edge < .5 else .5 for v in (x, y))
        state = {"t": round(t, 4), "base": shown[f], "depth": shown[f], "cam": [round(v, 5) for v in (x, y, zoom, side * (2 * k - 1))],
                 "mouths": [], "eyes": [], "heads": [], "talk": 0}
        for i, face in enumerate(faces):
            loud = 0
            for line, level in zip(scene["lines"], speech):
                j = int((math.floor(t * 15 + .01) / 15 - line["start"]) * fps) + 1  # a mouth changes 15 times a second
                if line["who"] == face["who"] and 0 <= j < len(level):
                    loud = float(level[j])
            if face["mouth"] and info["talk"]:
                state["mouths"].append([*face["mouth"], int(loud > .08)])
                if loud > .08:  # the louder, the wider: one of the drawings between closed and open
                    state["talk"] = min(len(info["talk"]) - 1, int(loud * 1.3 * len(info["talk"])))
            if info["blink"]:
                past = next((t - b for b in blinks[i] if 0 <= t - b < .165), None)
                shut = 0 if past is None else 1 if .03 <= past <= .13 else .5  # the lid half-way down for one frame
                state["eyes"] += [[*eye, shut] for eye in face["eyes"]]
            if "head" in face:
                turn = .006 * (.6 * math.sin(t * .9 + i * 2) + .4 * math.sin(t * 1.7 + i * 4.6)) + .010 * loud
                state["heads"].append([*face["head"], round(-.0025 * loud, 5), round(turn, 5)])
        fade = scene.get("fade", "")
        state["fade"] = round(min(ease(t / .5) if fade in ("in", "both") else 1,
                                  ease((count - 1 - f) / fps / .5) if fade in ("out", "both") else 1), 3)
        state.update({k: look[k] for k in ("light", "dust") if look.get(k)})
        if film["captions"]:
            state["caption"] = next(([text, film["cast"][line["who"]].get("colour", "#ffffff"), top] for line in scene["lines"]
                                     for text, start, end in line["shown"] if start <= t < end), None)
        if scene.get("title"):
            state["title"] = [scene["title"], scene.get("subtitle", ""), round(ease((t - .2) / .6), 3)]
        states.append(state)
    if film["captions"]:  # the same places and sizes as in player.html
        tall, hit = film["size"][1] > film["size"][0], {}
        for line in scene["lines"]:
            rows = 2 if tall and max(len(text) for text, _, _ in line["shown"]) > 28 else 1
            half = rows * .034 * min(film["size"]) / film["size"][1]
            middle = .10 + half if top else (.79 if tall else .93) - half
            for moment in (line["start"], (line["start"] + line["end"]) / 2, line["end"]):
                _, y, zoom, _ = states[min(count - 1, round(moment * fps))]["cam"]
                for face in faces:
                    if any(abs((spot[1] - y) * zoom + .5 - middle) < half + spot[3] * zoom for spot in [face["mouth"], *face["eyes"]] if spot):
                        hit.setdefault(face["who"], line["say"])
        for who, say in hit.items():
            print(f'note: scene {number + 1}, captions lie on the face of {who} (first at "{say}"). '
                  'Move the camera, or put them at the other end: "captions": "top"')
    return {"base": files, "talk": info["talk"], "blink": info["blink"], "depth": depths}, states


# --- the hidden browser ------------------------------------------------------

def chrome_path():
    names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"]
    apps = [f"/Applications/{n}.app/Contents/MacOS/{n}" for n in ("Google Chrome", "Chromium", "Microsoft Edge", "Brave Browser")]
    for path in [os.environ.get("CHROME"), *apps, *map(shutil.which, names)]:
        if path and os.path.exists(path):
            return path
    die("Google Chrome not found. Install it, or put the path of another Chromium browser in the variable CHROME")


class Chrome:
    """A browser window nobody sees, with its own empty profile. It is driven through a pipe, so no port is opened."""

    def __init__(self, size):
        self.profile = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        chrome_in, self.out = os.pipe()
        self.back, chrome_out = os.pipe()
        self.process = subprocess.Popen(
            ["/bin/sh", "-c", f'exec "$@" 3<&{chrome_in} 4>&{chrome_out}', "sh", chrome_path(), "--headless=new",
             "--remote-debugging-pipe", f"--user-data-dir={self.profile.name}", "--no-first-run", "--hide-scrollbars",
             "--allow-file-access-from-files", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader",
             "--force-color-profile=srgb", "about:blank"],
            pass_fds=(chrome_in, chrome_out), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(chrome_in)
        os.close(chrome_out)
        self.count, self.rest, self.session = 0, b"", None
        target = self.call("Target.createTarget", url="about:blank")["targetId"]
        self.session = self.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        self.call("Emulation.setDeviceMetricsOverride", width=size[0], height=size[1], deviceScaleFactor=1, mobile=False)

    def open(self, page, ready="window.load && window.draw"):
        self.call("Page.navigate", url=Path(page).as_uri())
        for _ in range(400):
            if self.js(f"document.readyState == 'complete' && !!({ready})"):
                return self
            self.js("new Promise(done => setTimeout(done, 50))")
        die(f"Chrome could not open {page}")

    def call(self, method, **params):
        self.count += 1
        message = {"id": self.count, "method": method, "params": params, **({"sessionId": self.session} if self.session else {})}
        data = json.dumps(message).encode() + b"\0"
        while data:
            data = data[os.write(self.out, data):]
        while True:
            while b"\0" not in self.rest:
                more = os.read(self.back, 1 << 20)
                if not more:
                    die("Chrome closed while it was drawing")
                self.rest += more
            answer, self.rest = self.rest.split(b"\0", 1)
            answer = json.loads(answer)
            if answer.get("id") == self.count:
                return answer["result"] if "result" in answer else die(f"Chrome: {answer['error'].get('message')}")

    def js(self, code):
        answer = self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in answer:
            details = answer["exceptionDetails"]
            die("drawing failed: " + str(details.get("exception", {}).get("description") or details.get("text"))[:800])
        return answer["result"].get("value")

    def load(self, files):
        self.js("load(" + json.dumps({k: [f.as_uri() for f in v] for k, v in files.items()}) + ")")

    def draw(self, state):
        self.js(f"draw({json.dumps(state)})")
        return self.shot("jpeg", quality=95, optimizeForSpeed=True)

    def shot(self, kind, **options):
        return base64.b64decode(self.call("Page.captureScreenshot", format=kind, **options)["data"])

    def close(self):
        os.close(self.out)
        os.close(self.back)
        self.process.terminate()
        self.process.wait()
        self.profile.cleanup()


# --- the film ----------------------------------------------------------------

def look(film, ready, seconds):
    """One page with small pictures of the film: the moments you ask for, or three from every scene."""
    fps, scenes = film["fps"], film["scenes"]
    wanted = [min(film["frames"] - 1, max(0, round(t * fps))) for t in seconds] or \
             [s["first"] + round(k * (s["frames"] - 1)) for s in scenes for k in (.08, .5, .95)]
    scale = 360 / min(film["size"])
    w, h = (round(n * scale / 2) * 2 for n in film["size"])
    across = 6 if h > w else 3
    page = Image.new("RGB", (across * w, math.ceil(len(wanted) / across) * h))
    pen, known, loaded = ImageDraw.Draw(page), {}, None
    chrome = Chrome((w, h)).open(PLAYER)
    with tempfile.TemporaryDirectory() as folder:
        for i, frame in enumerate(wanted):
            number = next(n for n, s in enumerate(scenes) if frame < s["first"] + s["frames"])
            if number not in known:
                known[number] = frames(film, number, ready[scenes[number]["picture"]])
            files, states = known[number]
            if loaded != number:
                chrome.load(files)
                loaded = number
            shot, spot = Path(folder) / f"{i}.jpg", (i % across * w, i // across * h)
            shot.write_bytes(chrome.draw(states[frame - scenes[number]["first"]]))
            page.paste(Image.open(shot), spot)
            pen.text((spot[0] + 6, spot[1] + 4), f"{number + 1}: {frame / fps:.1f} s", fill="yellow", font_size=22, stroke_width=3, stroke_fill="black")
    chrome.close()
    out = film["build"] / "look.jpg"
    page.save(out, quality=88)
    return out


def draw(film, ready, sound, output, windows=4):
    """Draws every scene as its own clip, a few at a time, and joins them with the sound. A scene that did not change is kept."""
    folder = film["build"] / "scenes"
    folder.mkdir(parents=True, exist_ok=True)
    clips, jobs = [], {}
    for number, scene in enumerate(film["scenes"]):
        files, states = frames(film, number, ready[scene["picture"]])
        used = [f for group in files.values() for f in group]
        # the name of a clip holds everything that decides how it looks
        mark = hashlib.sha1(json.dumps([states, film["size"], film["fps"], [(str(f), f.stat().st_mtime_ns) for f in used]]).encode()
                            + PLAYER.read_bytes()).hexdigest()[:16]
        clips.append(folder / f"{mark}.mp4")
        if not clips[-1].exists():
            jobs[clips[-1]] = (number, files, states)
    print(f"{len(clips)} scenes, {film['frames'] / film['fps']:.1f} s. To draw: {len(jobs)}", flush=True)
    if jobs:
        free = Queue()
        everyone = [Chrome(film["size"]).open(PLAYER) for _ in range(min(windows, len(jobs)))]
        for chrome in everyone:
            free.put(chrome)

        def work(job):
            clip, (number, files, states) = job
            part = clip.with_suffix(".part.mp4")
            pen = subprocess.Popen(
                ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(film["fps"]), "-i", "-",
                 "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "20", "-bf", "0", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(part)],
                stdin=subprocess.PIPE)
            chrome = free.get()
            try:
                chrome.load(files)
                for state in states:
                    pen.stdin.write(chrome.draw(state))
                pen.stdin.close()
            except BrokenPipeError:
                pass  # FFmpeg has stopped and said why
            finally:
                free.put(chrome)
            if pen.wait():
                die(f"FFmpeg could not write scene {number + 1}")
            part.replace(clip)
            print(f"scene {number + 1} drawn, {len(states)} frames", flush=True)

        pool = ThreadPoolExecutor(len(everyone))
        try:  # the longest scenes first, so that no window waits at the end
            list(pool.map(work, sorted(jobs.items(), key=lambda j: -len(j[1][2]))))
        finally:
            pool.shutdown(cancel_futures=True)
            for chrome in everyone:
                chrome.close()
    for old in set(folder.iterdir()) - set(clips):
        old.unlink()
    names = film["build"] / "scenes.txt"
    names.write_text("".join(f"file 'scenes/{c.name}'\n" for c in clips), encoding="utf-8")
    run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", names, "-i", sound, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", output)
