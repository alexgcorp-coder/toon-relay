"""The film file: read it, check it, and turn it into a page of prompts for the browser work."""
import json
import re
import subprocess
import sys
from pathlib import Path

PICTURES = (".png", ".jpg", ".jpeg", ".webp")
SOUNDS = (".wav", ".mp3", ".m4a", ".flac", ".ogg")
KEEP = ("Keep the picture exactly the same: same camera, same lines, same positions, same light. "
        "Change ONLY this: {} Nothing else changes. No text, no speech bubble.")


def die(message):
    sys.exit(f"toon-relay: {message}")


def run(*cmd, data=None):
    try:
        done = subprocess.run([str(c) for c in cmd], input=data, capture_output=True)
    except FileNotFoundError:
        die(f"{cmd[0]} not found. Install FFmpeg first: https://ffmpeg.org/download.html")
    if done.returncode:
        die(f"{cmd[0]} failed:\n{done.stderr.decode(errors='replace').strip()[-1500:]}")
    return done


def load(path):
    try:
        film = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        die(f"file not found: {path}")
    except json.JSONDecodeError as error:
        die(f"{path} is not valid JSON (line {error.lineno}): {error.msg}")
    if not isinstance(film, dict) or not film.get("scenes"):
        die("the film file has no scenes. See examples/who-is-there/film.json")
    film = {"title": Path(path).stem, "size": [1080, 1920], "fps": 30, "style": "", "cast": {}, "pictures": {},
            "music": [], "pronounce": {}, "captions": True, **film}
    size = film["size"]
    if not isinstance(size, list) or len(size) != 2 or not all(isinstance(n, int) and n > 0 and n % 2 == 0 for n in size):
        die("size must be two even numbers, for example [1080, 1920]")
    film["home"] = Path(path).resolve().parent
    film["build"] = film["home"] / "build"
    for name, picture in film["pictures"].items():
        for who in picture.setdefault("who", []):
            if who not in film["cast"]:
                die(f'picture {name}: "{who}" is not in the cast')
        if len(picture["who"]) > 6:
            die(f"picture {name}: at most 6 people can move in one picture")
        for pose in picture.setdefault("poses", {}):
            if pose in ("rest", "talk", "half", "blink", "depth"):
                die(f'picture {name}: a pose cannot be called "{pose}", that name has another meaning')
    for number, scene in enumerate(film["scenes"], 1):
        if scene.get("picture") not in film["pictures"]:
            die(f'scene {number}: the picture "{scene.get("picture")}" is not described under "pictures"')
        for line in scene.setdefault("lines", []):
            if not line.get("say") or line.get("who") not in film["cast"]:
                die(f'scene {number}: every line needs "say" and a "who" from the cast')
            line.setdefault("take", scene.get("take", "A"))
        for move in scene.setdefault("moves", []):
            if move.get("pose") != "rest" and move.get("pose") not in film["pictures"][scene["picture"]]["poses"]:
                die(f'scene {number}: picture {scene["picture"]} has no pose "{move.get("pose")}"')
    for track in film["music"]:
        first, last = track.setdefault("scenes", [1, len(film["scenes"])])
        if not 1 <= first <= last <= len(film["scenes"]):
            die(f'music {track.get("name")}: scenes {first} to {last} do not exist')
    return film


def find(film, folder, name, endings):
    """The file for a name, for example pictures/owl.png, or None."""
    paths = (film["home"] / folder / (name + end) for end in endings)
    return next((p for p in paths if p.is_file()), None)


def fresh(out, *sources):
    """True if a file made by this tool is newer than what it was made from. Looks at the moment a source was put in its place:
    a picture downloaded yesterday and moved here today is new."""
    return out.exists() and out.stat().st_mtime > max(s.stat().st_ctime for s in sources)


def lines(film):
    return [line for scene in film["scenes"] for line in scene["lines"]]


def takes(film):
    """Every recording with its lines, in film order."""
    found = {}
    for line in lines(film):
        found.setdefault(line["take"], []).append(line)
    return found


def shape(size):
    word = "Tall" if size[1] > size[0] else "Wide" if size[0] > size[1] else "Square"
    known = {"9:16": 9 / 16, "16:9": 16 / 9, "1:1": 1, "4:5": 4 / 5, "4:3": 4 / 3, "3:4": 3 / 4}
    ratio = min(known, key=lambda k: abs(known[k] - size[0] / size[1]))
    return f"{word} picture, {ratio}."


def sentence(text):
    text = " ".join(text.split())
    return text if not text or text[-1] in ".!?" else text + "."


def wanted(film):
    """Everything that has to be made in the browser, in the order to make it."""
    called = {who: person.get("short", f"the {who}") for who, person in film["cast"].items()}
    items, style = [], sentence(film["style"])

    def item(part, folder, name, text, attach=(), endings=PICTURES, needed=True):
        items.append({"part": part, "file": f"{folder}/{name}{endings[0]}", "path": find(film, folder, name, endings),
                      "text": " ".join(text.split()) if isinstance(text, str) else text, "attach": list(attach), "needed": needed})

    for who, person in film["cast"].items():
        if person.get("looks"):
            item("Characters", "cast", who, f"{sentence(person['looks'])} {style} Whole body, standing, seen from the front, "
                 "plain light background, eyes open, mouth closed. No text.", needed=False)
    used = dict.fromkeys(scene["picture"] for scene in film["scenes"])
    for name in used:
        picture = film["pictures"][name]
        attach = [f"cast/{who}.png" for who in picture["who"] if film["cast"][who].get("looks")]
        attach += [f"pictures/{other}.png" for other in picture.get("use", [])]
        same = "Same characters, same places, same drawing style as in the attached pictures." if attach else ""
        faces = "Eyes open, mouths closed, faces completely clear." if picture["who"] else ""
        room = f"All faces in the upper {'two thirds' if film['size'][1] > film['size'][0] else 'four fifths'} of the picture." if film["captions"] else ""
        item("Paintings", "pictures", name, f"{shape(film['size'])} {sentence(picture.get('paint', ''))} {same} {style} {faces} {room} "
             "No text, no speech bubble, nobody else.", attach)
    for name in used:
        picture = film["pictures"][name]
        speaking = [who for who in picture["who"]
                    if any(line["who"] == who for s in film["scenes"] if s["picture"] == name for line in s["lines"])]
        attach, everybody = [f"pictures/{name}.png"], " and ".join(called[who] for who in picture["who"])
        if speaking:
            mouths = " and ".join(called[who] for who in speaking)
            item("Edits", "pictures", f"{name}-talk", KEEP.format(
                f"{mouths} {'have their mouths' if len(speaking) > 1 else 'has the mouth'} wide open, as if saying a loud AH. "
                "Eyes, eyebrows, nose, hair, head and body do not change at all."), attach)
        if picture["who"]:
            item("Edits", "pictures", f"{name}-blink", KEEP.format(
                f"the eyes of {everybody} are gently closed, as in the middle of a blink: simple curved lines, eyelids in the "
                "colour of the skin. Heads, eyebrows, mouths and glasses stay exactly as they are."), attach)
        for pose, change in picture["poses"].items():
            item("Edits", "pictures", f"{name}-{pose}", KEEP.format(f"{sentence(change)} The faces stay exactly the same."), attach)
    for take, spoken in takes(film).items():
        item("Voices", "voices", take, blocks(film, spoken), endings=SOUNDS)
    for track in {t["name"]: t for t in film["music"]}.values():
        item("Music", "music", track["name"], sentence(track.get("prompt", "")) +
             " Instrumental: no vocals, no drums, no deep bass, with gaps for people talking.", endings=SOUNDS[1:] + SOUNDS[:1])
    return items


def blocks(film, spoken):
    """The lines of one recording as [who, note, text]. A speaker cannot have two blocks in a row, so those are joined."""
    out = []
    for line in spoken:
        person = film["cast"][line["who"]]
        text = line["say"].replace("|", " ")
        for written, said in film["pronounce"].items():
            text = re.sub(rf"\b{re.escape(written)}\b", said, text)
        note = f"{sentence(person.get('sounds', ''))} {sentence(line.get('mood', ''))}".strip()
        if out and out[-1][0] == line["who"]:
            out[-1][2] += f" <short pause> {text}"
        else:
            out.append([line["who"], note, text])
    return out


def length(film):
    """A guess in seconds, before anything is recorded: about 2.6 spoken words a second."""
    total = 0
    for scene in film["scenes"]:
        spoken = sum(len(line["say"].split()) / 2.6 + .35 + line.get("pause", 0) for line in scene["lines"])
        total += scene.get("seconds") or spoken + .6
    return total


def prompts(film, everything=False):
    """One page with every prompt that is still needed, each with the file name to save it as."""
    items = [i for i in wanted(film) if everything or not i["path"]]
    page = [f"# {film['title']}: prompts", "", "Make these from top to bottom. Save every file under the name in its heading, "
            f"in the folder of the film. How to do it in the browser: {Path(__file__).parents[1] / 'docs/browser.md'}", ""]
    part = None
    for item in items:
        if item["part"] != part:
            part = item["part"]
            page += [f"## {part}", ""]
        page += [f"### {item['file']}", ""]
        if item["attach"]:
            page += ["Attach: " + ", ".join(f"`{a}`" for a in item["attach"]), ""]
        if part == "Voices":
            names = dict.fromkeys(who for who, _, _ in item["text"])
            page += ["Speakers: " + ", ".join(f"{who} = {film['cast'][who].get('voice', 'choose a voice')}" for who in names), ""]
            for who, note, text in item["text"]:
                page += [f"{who}: *{note}*", "", "```text", text, "```", ""]
        else:
            page += ["```text", item["text"], "```", ""]
    path = film["home"] / "prompts.md"
    path.write_text("\n".join(page), encoding="utf-8")
    return path, items


def complete(film, parts=None):
    """Stops with a list of everything that is still missing, in the whole film or only in some parts of the prompts page."""
    missing = [i["file"] for i in wanted(film) if i["needed"] and not i["path"] and i["part"] in (parts or i["part"])]
    if missing:
        die("still missing:\n  " + "\n  ".join(missing) + "\nThe command prompts writes a page that says how to make them.")
