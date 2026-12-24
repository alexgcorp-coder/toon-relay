"""Run: python3 -m unittest discover tests   (needs numpy, Pillow, FFmpeg and Chrome)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from editor import check, film, pictures, voices  # noqa: E402

TALL, WIDE = (540, 960), (960, 540)


def cli(*args):
    return subprocess.run([sys.executable, ROOT / "toon_relay.py", *map(str, args)], capture_output=True, text=True)


def painting(path, size=TALL, talk=(), blink=False, shift=0):
    """Two round people on a hill. talk holds the numbers of those with an open mouth."""
    (w, h), im = size, Image.new("RGB", size, "#9cc7e8")
    pen = ImageDraw.Draw(im)
    pen.rectangle([0, h * .75, w, h], fill="#5d9a5b")
    for i, x in enumerate((.3, .7)):
        x, y, r = x * w + shift, (.35 + .1 * i) * h, .15 * min(size)
        pen.ellipse([x - r, y - r, x + r, y + r], fill="#f2c79b", outline="black", width=4)
        for side in (-1, 1):
            ex, ey, e = x + side * r * .4, y - r * .25, r * .17
            pen.line([ex - e, ey, ex + e, ey], fill="black", width=4) if blink else pen.ellipse([ex - e, ey - e, ex + e, ey + e], fill="black")
        if i in talk:
            pen.ellipse([x - r * .3, y + r * .2, x + r * .3, y + r * .75], fill="#7a1f2b")
        else:
            pen.line([x - r * .3, y + r * .45, x + r * .3, y + r * .45], fill="black", width=4)
    im.save(path)


def recording(path, spoken, seconds):
    """A tone at every [start, end], quiet in between."""
    t = np.arange(int(seconds * 48000)) / 48000
    tone = np.sin(2 * np.pi * 220 * t) * .5 * sum((t >= a) & (t < b) for a, b in spoken)
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 48000, 0, "NONE", ""))
        out.writeframes((tone * 32767).astype("<i2").tobytes())


class Relay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def film(self, size=TALL, **changes):
        """A film of two scenes and two seconds: Ann speaks in the first one, Ben in the second."""
        for name in ("pictures", "voices"):
            (self.dir / name).mkdir(exist_ok=True)
        painting(self.dir / "pictures/hill.png", size)
        painting(self.dir / "pictures/hill-talk.png", size, talk=(0, 1))
        painting(self.dir / "pictures/hill-blink.png", size, blink=True)
        recording(self.dir / "voices/A.wav", [(.5, 1), (2, 2.5)], 3)
        plan = {"title": "Hill", "size": size, "cast": {"ann": {}, "ben": {}}, "pictures": {"hill": {"who": ["ann", "ben"]}}, "scenes": [
            {"picture": "hill", "seconds": 1, "from": [.5, .5, 1], "to": [.5, .5, 1], "lines": [{"who": "ann", "say": "Hello.", "cut": [.4, 1.1], "at": .4}]},
            {"picture": "hill", "seconds": 1, "from": [.5, .5, 1], "to": [.5, .5, 1], "lines": [{"who": "ben", "say": "Hi.", "cut": [1.9, 2.6], "at": .4}]}]}
        path = self.dir / "film.json"
        path.write_text(json.dumps({**plan, **changes}))
        return path

    def refused(self, text, function, *args):
        with self.assertRaises(SystemExit) as stop:
            function(*args)
        self.assertIn(text, str(stop.exception))

    # --- pictures

    def test_mouths_and_eyes_belong_to_the_right_person(self):
        for size in (TALL, WIDE):
            found = {face["who"]: face for face in pictures.prepare(film.load(self.film(size)))["hill"]["faces"]}
            for person, x, y in ((found["ann"], .3, .35), (found["ben"], .7, .45)):
                self.assertAlmostEqual(person["mouth"][0], x, delta=.02)
                self.assertGreater(person["mouth"][1], y)
                self.assertEqual(len(person["eyes"]), 2)
                self.assertTrue(all(eye[1] < person["mouth"][1] for eye in person["eyes"]))

    def test_a_half_open_mouth_is_the_painted_mouth_less_tall(self):
        heights = []
        for file in pictures.prepare(film.load(self.film()))["hill"]["talk"]:
            red, green, _ = np.moveaxis(np.asarray(Image.open(file).convert("RGB"), int)[:, round(.3 * TALL[0])], 1, 0)
            heights.append(int((red > 2 * green).sum()))
        self.assertEqual(len(heights), 4)
        self.assertTrue(5 < heights[0] < heights[1] - 5 < heights[2] - 10 < heights[3] - 15, heights)

    def test_bad_edits_are_refused(self):
        plan = film.load(self.film())
        painting(self.dir / "pictures/hill-talk.png", talk=(0, 1), shift=9)
        self.refused("does not line up", pictures.prepare, plan)
        painting(self.dir / "pictures/hill-talk.png")
        self.refused("looks the same", pictures.prepare, plan)
        painting(self.dir / "pictures/hill-talk.png", talk=(0,))
        self.refused("no open mouth found for ben", pictures.prepare, plan)

    def test_two_pictures_on_top_of_each_other_are_not_a_movement(self):
        files = [self.dir / f"{name}.png" for name in ("start", "end", "moved", "faded")]
        for file, x in zip(files, (100, 300, 200)):
            im = Image.new("RGB", TALL, "#27315e")
            ImageDraw.Draw(im).ellipse([x, 400, x + 120, 520], fill="#f6a43c")
            im.save(file)
        Image.blend(Image.open(files[0]), Image.open(files[1]), .5).save(files[3])
        self.assertFalse(pictures.ghostly(files[:2], files[2:3]))
        self.assertTrue(pictures.ghostly(files[:2], files[3:]))

    def test_a_file_moved_into_place_is_new_whatever_its_date(self):
        plan = film.load(self.film())
        first = pictures.prepare(plan)["hill"]["depth"]["rest"].stat().st_mtime_ns
        painting(self.dir / "other.png")
        os.utime(self.dir / "other.png", (1e9, 1e9))
        time.sleep(.05)
        os.replace(self.dir / "other.png", self.dir / "pictures/hill.png")
        self.assertGreater(pictures.prepare(plan)["hill"]["depth"]["rest"].stat().st_mtime_ns, first)

    # --- voices

    def test_lines_are_found_by_their_words(self):
        script = [["who", "is", "there"], ["me"], ["your", "neighbour"]]
        self.assertEqual(voices.places(script, "um who is there me your neighbor".split()), [[1, 2, 3], [4], [5, 6]])
        swapped = voices.places(script, "your neighbour who is there me".split())
        self.assertEqual((swapped[0], swapped[1], swapped[2][0], swapped[2][-1]), ([2, 3, 4], [5], 0, 1))

    @unittest.skipUnless(shutil.which("say") and shutil.which("whisper-cli") and any(voices.EARS.glob("ggml-*.bin")), "needs a Mac with whisper.cpp")
    def test_a_real_recording_is_cut_in_its_pauses(self):
        spoken, whole, truth = ["Good morning, captain.", "Where is the ship?", "It left without us."], [np.zeros(24000)], []
        for text in spoken:
            subprocess.run(["say", "-o", self.dir / "a.aiff", text], check=True)
            a = voices.audio(self.dir / "a.aiff")[:, 0]
            loud, start = np.flatnonzero(np.abs(a) > .02), sum(map(len, whole))
            truth.append([(start + loud[0]) / 48000, (start + loud[-1]) / 48000])
            whole += [a, np.zeros(33600)]
        with wave.open(str(self.dir / "take.wav"), "wb") as out:
            out.setparams((1, 2, 48000, 0, "NONE", ""))
            out.writeframes((np.concatenate(whole) * 32767).astype("<i2").tobytes())
        lines = [{"say": text} for text in spoken]
        voices.match(voices.audio(self.dir / "take.wav")[:, 0], lines, voices.hear(self.dir / "take.wav", self.dir / "heard.json"))
        for line, (start, end) in zip(lines, truth):
            self.assertTrue(start - .35 < line["cut"][0] <= start + .03 and end - .03 <= line["cut"][1] < end + .45, (line, start, end))

    def test_long_captions_break_near_the_middle(self):
        self.assertEqual(voices.pieces("Short."), ["Short."])
        self.assertEqual(voices.pieces("They had that argument for the next eleven years."), ["They had that argument for", "the next eleven years."])
        self.assertEqual(voices.pieces("One|two"), ["One", "two"])

    # --- the whole film

    def test_film(self):
        path, out = self.film(), self.dir / "out.mp4"
        done = cli("film", path, "-o", out, "--windows", 2)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("To draw: 2", done.stdout)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        frames = np.frombuffer(raw, "uint8").reshape(-1, TALL[1], TALL[0], 3).astype(int)
        self.assertEqual(len(frames), 60)

        def open_mouth(second, person):
            x, y = round((.3, .7)[person] * TALL[0]), round((.35 + .1 * person) * TALL[1] + .15 * TALL[0] * .5)
            red, green, _ = frames[round(second * 30), y - 14:y + 14, x - 14:x + 14].mean((0, 1))
            return red > 1.8 * green
        self.assertEqual([open_mouth(t, p) for t in (.1, .65, 1.1, 1.65) for p in (0, 1)],
                         [False, False, True, False, False, False, False, True])
        # only what changed is drawn again
        self.assertIn("To draw: 0", cli("film", path, "-o", out).stdout)
        plan = json.loads(path.read_text())
        plan["scenes"][0]["seconds"] = 1.2  # the second scene now starts later, but looks the same
        path.write_text(json.dumps(plan))
        self.assertIn("To draw: 1", cli("film", path, "-o", out).stdout)

    def test_a_scene_that_fails_stops_the_run(self):
        path = self.film()
        code = ("import sys; sys.path.insert(0, sys.argv[1]); from editor import draw; import toon_relay\n"
                "def broken(self, state): draw.die('the pen broke')\n"
                "draw.Chrome.draw = broken; sys.argv = ['x', 'film', sys.argv[2], '-o', sys.argv[2] + '.mp4', '--windows', '1']; toon_relay.main()")
        done = subprocess.run([sys.executable, "-c", code, ROOT, path], capture_output=True, text=True, timeout=60)
        self.assertEqual((done.returncode, "the pen broke" in done.stderr), (1, True))

    def test_flashes(self):
        strobe = np.repeat(np.arange(60)[:, None, None] // 3 % 2, 16, 1).repeat(16, 2).astype(float)
        self.assertEqual(check.flashes(strobe, 30)[0], 1)
        fade = np.linspace(0, 1, 60)[:, None, None] * np.ones((1, 16, 16))
        self.assertEqual(check.flashes(fade, 30)[0], 0)

    # --- messages

    def test_prompts_and_what_is_missing(self):
        path = self.film(cast={"ann": {"looks": "Ann in a red coat"}, "ben": {}}, music=[{"name": "tune", "prompt": "A slow waltz"}])
        (self.dir / "pictures/hill.png").unlink()
        self.assertEqual(cli("prompts", path).returncode, 0)
        page = (self.dir / "prompts.md").read_text()
        for part in ("### cast/ann.png", "### pictures/hill.png", "Attach: `cast/ann.png`", "### music/tune.mp3"):
            self.assertIn(part, page)
        self.assertNotIn("hill-talk", page)  # that one is there already
        done = cli("film", path, "-o", self.dir / "out.mp4")
        self.assertEqual(done.returncode, 1)
        self.assertIn("still missing:\n  pictures/hill.png\n  music/tune.mp3", done.stderr)

    def test_mistakes_in_the_film_file(self):
        for changes, message in (({"scenes": []}, "no scenes"), ({"size": [541, 960]}, "two even numbers"), ({"size": "9:16"}, "two even numbers"),
                                 ({"pictures": {}}, "is not described"), ({"pictures": {"hill": {"poses": {"blink": "x"}}}}, "another meaning"),
                                 ({"cast": {"ann": {}}}, "not in the cast"), ({"music": [{"name": "a", "scenes": [1, 9]}]}, "do not exist")):
            path = self.film()
            path.write_text(json.dumps({**json.loads(path.read_text()), **changes}))
            self.refused(message, film.load, path)
        done = cli("sound", self.dir / "nothing.json")
        self.assertEqual((done.returncode, "Traceback" in done.stderr), (1, False))


if __name__ == "__main__":
    unittest.main()
