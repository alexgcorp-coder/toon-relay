"""Paintings: checks that every edit lines up, finds mouths and eyes, makes depth maps and in-between pictures."""
import hashlib
import itertools
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .film import PICTURES, die, find, fresh

WIDE = 756  # paintings are compared at this width
HERE = Path(__file__)  # after an update of this file, everything made with it is made again
HEIGHTS = (.35, .6, .8)  # how far a mouth opens in the drawings between closed and wide open
BUILDING = threading.Lock()


def small(path, width=WIDE):
    im = Image.open(path).convert("RGB")
    return im.resize((width, round(width * im.height / im.width)), Image.LANCZOS)


def drift(a, b):
    """How many pixels picture b has moved against picture a."""
    fa, fb = (np.fft.fft2(x - x.mean()) for x in (np.asarray(p.convert("L"), float) for p in (a, b)))
    near = np.fft.ifft2(fa * np.conj(fb)).real
    y, x = np.unravel_index(near.argmax(), near.shape)
    h, w = near.shape
    return int((x + w // 2) % w - w // 2), int((y + h // 2) % h - h // 2)


def changed(a, b):
    """An oval [x, y, half width, half height] round every place where b differs from a, biggest first. 0 to 1 across the picture."""
    step = 6
    diff = np.abs(np.asarray(a, int) - np.asarray(b, int)).max(2) > 45
    h, w = (n // step for n in diff.shape)
    todo = {(y, x) for y, x in np.argwhere(diff[:h * step, :w * step].reshape(h, step, w, step).mean((1, 3)) > .12).tolist()}
    found = []
    while todo:
        stack, spot = [todo.pop()], []
        while stack:
            y, x = stack.pop()
            spot.append((y, x))
            near = {(y + i, x + j) for i in range(-2, 3) for j in range(-2, 3)} & todo
            todo -= near
            stack += near
        if len(spot) > 2:
            ys, xs = zip(*spot)
            x0, x1, y0, y1 = min(xs) / w, (max(xs) + 1) / w, min(ys) / h, (max(ys) + 1) / h
            found.append((len(spot), [round(v, 4) for v in ((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * .62 + .005, (y1 - y0) * .62 + .003)]))
    return [oval for _, oval in sorted(found, reverse=True)]


def edit(film, name, kind, base):
    """The painting NAME-kind and the places where it differs from NAME."""
    path = find(film, "pictures", f"{name}-{kind}", PICTURES)
    if not path:
        return None, []
    other = small(path)
    if other.size != base.size:
        die(f"{path.name} has another shape than {name}. Make the edit again")
    dx, dy = drift(base, other)
    if max(abs(dx), abs(dy)) > 1:
        die(f"{path.name} does not line up with {name}: moved {dx} across and {dy} down, of {WIDE} pixels. Make the edit again")
    places = changed(base, other)
    if not places:
        die(f"{path.name} looks the same as {name}")
    if len(places) > 15:
        die(f"{path.name} differs from {name} in {len(places)} places, not only where it should. Make the edit again")
    return path, places


def mac(program, *args):
    """Runs one of the two small Swift programs. False where they cannot be built: the film still works, with a simpler result."""
    if sys.platform != "darwin":
        return False
    source = HERE.with_name(f"{program}.swift")
    built = Path.home() / ".cache/toon-relay" / f"{program}-{hashlib.sha1(source.read_bytes()).hexdigest()[:10]}"
    with BUILDING:
        if not built.exists():
            tools = "/Library/Developer/CommandLineTools"  # these work even if Xcode's licence was never accepted
            own = os.path.exists(f"{tools}/usr/bin/swiftc")
            swift = f"{tools}/usr/bin/swiftc" if own else shutil.which("swiftc")
            if not swift:
                return False
            built.parent.mkdir(parents=True, exist_ok=True)
            half = built.with_name(f"{built.name}-{os.getpid()}")
            subprocess.run([swift, "-O", *(["-sdk", f"{tools}/SDKs/MacOSX.sdk"] if own else []), source, "-o", half],
                           capture_output=True, env={**os.environ, "DEVELOPER_DIR": tools} if own else None)
            if not half.exists():
                return False
            half.replace(built)
    return subprocess.run([built, *map(str, args)], capture_output=True).returncode == 0


def depth(film, name, base):
    """Depth map: white is near, black is far. Your own NAME-depth picture wins. Otherwise a guess:
    the ground comes nearer towards the bottom, and things stand up where they touch it."""
    own = find(film, "pictures", f"{name}-depth", PICTURES)
    if own:
        return own
    source = find(film, "pictures", name, PICTURES)
    out = film["build"] / "depth" / f"{name}.png"
    if fresh(out, source, HERE):
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h = base.size
    z = (.12 + .78 * np.clip((np.linspace(0, 1, h) - .35) / .65, 0, 1) ** 1.1)[:, None] * np.ones((1, w))
    with tempfile.TemporaryDirectory() as folder:
        mac("mac_cutout", source, folder)
        things = []
        for file in Path(folder).glob("*.png"):
            mask = Image.open(file).convert("L").resize((w, h)).filter(ImageFilter.MaxFilter(5))
            solid = np.asarray(mask) > 127
            if solid.mean() > .002:
                things.append((np.flatnonzero(solid.any(1)).max() / h, mask))
    for foot, mask in sorted(things, key=lambda t: t[0]):  # what stands further back comes first
        soft, edge = (np.asarray(mask.filter(ImageFilter.GaussianBlur(r)), float) / 255 for r in (28, 1.6))
        z = z * (1 - edge) + (.30 + .62 * np.clip((foot - .35) / .65, 0, 1) + .10 * (soft - .5)) * edge
    Image.fromarray((np.clip(z, 0, 1) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.2)).save(out)
    return out


def ghostly(ends, steps):
    """True if the drawings in between have washed-out colours that neither end has: two pictures on top of each other, not a movement."""
    pictures = [np.asarray(small(p, 1080), np.int16) for p in (*ends, *steps)]
    moved = np.abs(pictures[0] - pictures[1]).max(2) > 45
    if not moved.any():
        return False
    colours = [(p[moved] >> 4) @ [256, 16, 1] for p in pictures]
    known = np.bincount(np.concatenate(colours[:2]), minlength=4096) > max(2, .004 * moved.sum())
    known = np.pad(known.reshape(16, 16, 16), 1)
    for axis in range(3):
        known = known | np.roll(known, 1, axis) | np.roll(known, -1, axis)
    known = known[1:-1, 1:-1, 1:-1].reshape(-1)
    strange = [1 - known[c].mean() for c in colours]
    return max(strange[2:]) - max(strange[:2]) > .015  # clean movements stay under .006, washed-out ones start at .03


def between(film, name, start, end, count):
    """The drawings between two poses ("rest" is the painting itself). Empty where they cannot be made or do not come out clean:
    then the pose changes at once, like in simple cartoons."""
    if start > end:
        return between(film, name, end, start, count)[::-1]
    sources = [find(film, "pictures", name if version == "rest" else f"{name}-{version}", PICTURES) for version in (start, end)]
    folder = film["build"] / "between"
    files = [folder / f"{name}~{start}~{end}~{i}.png" for i in range(1, count + 1)]
    failed = folder / f"{name}~{start}~{end}~failed"
    if fresh(failed, *sources, HERE):
        return []
    if not all(fresh(f, *sources, HERE) for f in files):
        folder.mkdir(parents=True, exist_ok=True)
        with Image.open(sources[0]) as first:
            width = min(first.width, round(film["size"][0] * 1.4)) // 2 * 2  # sharp enough for a close-up
        size = (width, round(width * film["size"][1] / film["size"][0] / 2) * 2)
        with tempfile.TemporaryDirectory() as temp:
            ends = [Path(temp) / f"{i}.png" for i in range(2)]
            for source, out in zip(sources, ends):
                Image.open(source).convert("RGB").resize(size, Image.LANCZOS).save(out)
            if not mac("mac_between", *ends, count, folder / f"{name}~{start}~{end}~"):
                return []
        if ghostly(sources, files):
            failed.touch()
            print(f"note: {name}: no clean drawings between {start} and {end}, so the pose changes at once")
            return []
    return files


def spread(mask, by):
    """A black and white mask made wider, or thinner if by is negative."""
    kind = ImageFilter.MaxFilter if by > 0 else ImageFilter.MinFilter
    return np.asarray(Image.fromarray(mask).filter(kind(2 * abs(by) + 1)))


def touching(mask, seed):
    """The parts of a mask that hang together with the seed."""
    while True:
        more = np.minimum(spread(seed, 1), mask)
        if (more == seed).all():
            return seed
        seed = more


def half_open(base, talk, oval):
    """One mouth, open a little, more, and nearly wide open: the painted open mouth made less tall, towards the line of the closed one.
    Only the mouth itself: a chin or a nose that changed a little too stays out. Returns where it is and the pictures of it."""
    (h, w), (cx, cy, rx, ry), dot = base.shape[:2], oval, max(1, round(base.shape[1] / 540))
    box = np.s_[max(0, int((cy - ry * 1.4) * h)):int((cy + ry * 1.4) * h), max(0, int((cx - rx * 1.3) * w)):int((cx + rx * 1.3) * w)]
    a, b = base[box].astype(np.float32), talk[box].astype(np.float32)
    differs = (np.abs(a - b).max(2) > 30).astype("uint8") * 255
    solid, thick = differs, 0
    while (thinner := spread(solid, -1)).any():
        solid, thick = thinner, thick + 1
    if thick <= 2 * dot:
        return box, []  # so small that nobody sees more than open and closed
    # the thickest change is the inside of the mouth. Thin lines next to it, like the chin, are cut off
    inside = touching(spread(spread(differs, -2 * dot), 2 * dot), solid)
    mouth = np.minimum(spread(inside, 5 * dot), touching(differs, inside))
    mouth = spread(spread(mouth, 3 * dot), -3 * dot)  # where the closed line is as dark as the inside, nothing differs: fill that gap
    ink = np.where((a.mean(2) < np.median(a[mouth > 0].mean(1)) - 25) & (np.maximum(mouth, differs) > 0), 255, 0).astype("uint8")
    line = touching(ink, np.minimum(ink, mouth))  # the line of the closed mouth
    y, seen = np.arange(len(a)), (np.minimum(line, mouth) > 0).sum(1)
    middle = (seen * y).sum() / seen.sum() if seen.sum() > 10 * dot ** 2 else np.flatnonzero(mouth.any(1))[0] + 2 * dot

    def soft(mask):
        return np.asarray(Image.fromarray(mask).filter(ImageFilter.GaussianBlur(dot * .5)), np.float32)[..., None] / 255
    ends, shape, steps = soft(spread(np.where(mouth > 0, 0, line).astype("uint8"), 2 * dot)), soft(mouth), []
    face = a * (1 - ends) + b * ends  # the closed line can be wider than the open mouth: its ends go
    for height in HEIGHTS:
        rows = middle + (y - middle) / height
        first = np.clip(rows, 0, len(a) - 2).astype(int)
        part = np.clip(rows - first, 0, 1)[:, None, None]
        strength = (shape[first] * (1 - part) + shape[first + 1] * part) * ((rows >= 0) & (rows <= len(a) - 1))[:, None, None]
        steps.append((face * (1 - strength) + (b[first] * (1 - part) + b[first + 1] * part) * strength).astype("uint8"))
    return box, steps


def lips(film, name, talk, people):
    """The painting with every mouth a little open, more, nearly wide open. Empty if no mouth is big enough."""
    path = find(film, "pictures", name, PICTURES)
    files = [film["build"] / "between" / f"{name}~mouth~{i}.png" for i in range(1, len(HEIGHTS) + 1)]
    ovals = [p["mouth"] for p in people if p["mouth"]]
    mark = files[0].with_name(f"{name}~mouth.json")  # the places can be changed by hand in the film file
    if not (all(fresh(f, path, talk, HERE) for f in (*files, mark)) and mark.read_text() == json.dumps(ovals)):
        files[0].parent.mkdir(parents=True, exist_ok=True)
        with Image.open(path) as first:
            width = min(first.width, round(film["size"][0] * 1.4))  # sharp enough for a close-up
        base, wide = (np.asarray(small(p, width)) for p in (path, talk))
        pictures = [base.copy() for _ in files]
        for oval in ovals:
            box, steps = half_open(base, wide, oval)
            for picture, step in zip(pictures, steps or [wide[box]] * len(files)):
                picture[box] = step
        for picture, file in zip(pictures, files):
            Image.fromarray(picture).save(file, compress_level=1)
        mark.write_text(json.dumps(ovals))
    return files


def eyes_of(places, count):
    """Groups the changes of a blink into faces, from left to right: two alike side by side, or one alone. Other small changes are left out."""
    def size(e):
        return e[2] * e[3]
    groups = [([e], size(e)) for e in places]
    for a, b in itertools.combinations(places, 2):
        apart, wide = abs(a[0] - b[0]), max(a[2], b[2])
        if abs(a[1] - b[1]) < 1.5 * max(a[3], b[3]) and apart < 6 * wide and max(size(a), size(b)) < 4 * min(size(a), size(b)):
            groups.append(([a, b], 4 * (size(a) + size(b)) / max(1, apart / wide / 3)))
    chosen = []
    for group, _ in sorted(groups, key=lambda g: -g[1]):
        if len(chosen) < count and not any(e in other for e in group for other in chosen):
            chosen.append(group)
    return sorted(chosen, key=lambda g: g[0][0] + g[-1][0])


def around(ovals):
    """One oval round several."""
    x0, x1 = min(o[0] - o[2] for o in ovals), max(o[0] + o[2] for o in ovals)
    y0, y1 = min(o[1] - o[3] for o in ovals), max(o[1] + o[3] for o in ovals)
    return [round(float(v), 4) for v in ((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2)]


def faces(film, name, talk, mouths, eyes):
    """Who is where: mouths and eyes belong to the people in "who", from left to right."""
    picture, tall = film["pictures"][name], film["size"][1] / film["size"][0]
    people = [{"who": who, "mouth": None, "eyes": []} for who in picture["who"]]
    speaking = [p for p in people if any(line["who"] == p["who"] for s in film["scenes"] if s["picture"] == name for line in s["lines"])]
    for person, group in zip(people, eyes_of(picture.get("eyes") or eyes, len(people))):
        person["eyes"] = group
    if picture.get("mouths"):  # places given by hand
        for person in people:
            person["mouth"] = picture["mouths"].get(person["who"])
    elif talk:
        def apart(place, person):
            x, y = np.mean([e[:2] for e in person["eyes"]], 0)
            return math.hypot(place[0] - x, (place[1] - y) * tall) / max(e[2] for e in person["eyes"]) if place[1] > y else math.inf
        # an edit sometimes changes the eyes a little too: a mouth is a change below them, near the same face
        free = [m for m in mouths if not any(abs(m[0] - e[0]) < e[2] and abs(m[1] - e[1]) < e[3] for p in people for e in p["eyes"])]
        seen = [p for p in people if p["eyes"]]
        for person in speaking:
            mine = [m for m in free if person in seen and apart(m, person) < 8 and person is min(seen, key=lambda p: apart(m, p))]
            person["mouth"] = around(mine) if mine else None
        rest = [p for p in speaking if not p["mouth"] and not p["eyes"]]
        for person, mouth in zip(rest, sorted(free[:len(rest)])):
            person["mouth"] = mouth
        lost = [p["who"] for p in speaking if not p["mouth"]]
        if lost:
            die(f"no open mouth found for {' and '.join(lost)} in {name}-talk. Look at build/check/{name}.jpg, make the edit again, "
                f'or give the place by hand: "mouths": {{"{lost[0]}": [x, y, half width, half height]}}')
    for person in people:
        if person["mouth"]:
            x, y, _, ry = person["mouth"]
            up = y - np.mean([e[1] for e in person["eyes"]]) if person["eyes"] else 0
            up = float(up if up > ry * .5 else ry * 2)
            person["head"] = [x, y - 1.4 * up, 2.5 * up * tall, 2.6 * up]
    return people


def prepare(film):
    """Looks at every painting once. Also draws build/check/NAME.jpg, so that a person or an agent can see what was found."""
    def one(name):
        path = find(film, "pictures", name, PICTURES)
        base = small(path)
        if abs(math.log(base.width / base.height * film["size"][1] / film["size"][0])) > .03:
            die(f"{path.name} does not have the shape of the film ({film['size'][0]}x{film['size'][1]})")
        talk, mouths = edit(film, name, "talk", base)
        blink, eyes = edit(film, name, "blink", base)
        poses = {pose: edit(film, name, pose, base)[0] for pose in film["pictures"][name]["poses"]}
        people = faces(film, name, talk, mouths, eyes)
        info = {"base": path, "faces": people, "talk": [*lips(film, name, talk, people), talk] if talk else [], "blink": [blink] if blink else [],
                "depth": {"rest": depth(film, name, base), **{p: depth(film, f"{name}-{p}", small(file)) for p, file in poses.items()}}}
        sheet(film, name, base, info)
        return info
    names = list(dict.fromkeys(scene["picture"] for scene in film["scenes"]))
    with ThreadPoolExecutor(3) as pool:
        return dict(zip(names, pool.map(one, names)))


def sheet(film, name, base, info):
    w, h = base.size
    page = Image.new("RGB", (w * 2, h))
    page.paste(base, (0, 0))
    page.paste(Image.open(info["depth"]["rest"]).convert("RGB").resize((w, h)), (w, 0))
    pen = ImageDraw.Draw(page)
    for i in range(1, 10):
        pen.line([(w * i / 10, 0), (w * i / 10, h)], fill="#7088c0")
        pen.line([(0, h * i / 10), (w, h * i / 10)], fill="#7088c0")
        for spot in ((w * i / 10 + 3, 2), (3, h * i / 10 + 2)):
            pen.text(spot, f".{i}", fill="white", font_size=20, stroke_width=2, stroke_fill="black")
    for person in info["faces"]:
        for oval, colour in [(person["mouth"], "red"), (person.get("head"), "deepskyblue"), *((e, "lime") for e in person["eyes"])]:
            if oval:
                x, y, rx, ry = oval
                pen.ellipse([(x - rx) * w, (y - ry) * h, (x + rx) * w, (y + ry) * h], outline=colour, width=4)
        if person["mouth"]:
            pen.text((person["mouth"][0] * w, (person["mouth"][1] + person["mouth"][3]) * h + 6), person["who"],
                     fill="red", font_size=28, anchor="ma", stroke_width=2, stroke_fill="white")
    out = film["build"] / "check" / f"{name}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out, quality=88)
