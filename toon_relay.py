#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""Toon Relay: from a script to an animated film of a few minutes.

  prompts  the pictures, voices and music that are still missing, ready to paste
  ask      a page for a second agent: check the script, the sound or the film
  sound    cut the voices by their words, add music and effects, make captions
  look     small pictures of the film, before everything is drawn
  film     draw the film, join it with the sound and test it
  check    test any finished video

Needs Python 3.10+, numpy, Pillow, FFmpeg, Google Chrome and whisper.cpp.
Everything here runs on your computer and sends nothing anywhere.
"""
import argparse
import os
import sys
from pathlib import Path

try:
    from editor import check, draw, film, pictures, relay, voices
except ModuleNotFoundError as error:
    if error.name not in ("numpy", "PIL"):
        raise
    sys.exit("toon-relay: numpy and Pillow are missing. Run: python3 -m pip install numpy pillow   "
             "(or start this script with: uv run toon_relay.py ...)")


def cmd_prompts(args):
    plan = film.load(args.film)
    path, items = film.prompts(plan, args.all)
    seconds, parts = film.length(plan), {}
    for item in film.wanted(plan):
        parts[item["part"]] = parts.get(item["part"], 0) + 1
    print(f"about {relay.clock(seconds)[:-2]} minutes, {len(plan['scenes'])} scenes. "
          + ", ".join(f"{part}: {count}" for part, count in parts.items()))
    if not 110 <= seconds <= 250:
        print("note: this works best for films of 2 to 4 minutes")
    for take, spoken in film.takes(plan).items():
        if len({line["who"] for line in spoken}) > 2:
            print(f'note: take {take} has more than two speakers. AI Studio records two at a time, so give some scenes another "take"')
    print(f"{path}: {len(items)} still to make")


def cmd_ask(args):
    plan = film.load(args.film)
    if args.what != "script":
        film.complete(plan, ("Voices", "Music"))
        voices.make(plan)
    page = relay.ask(plan, args.what, args.video)
    print(f'Tell the second agent: Read "{page}" and do what it says.')


def cmd_sound(args):
    plan = film.load(args.film)
    film.complete(plan, ("Voices", "Music"))
    sound = voices.make(plan)
    for scene, time, who, say, take, cut, heard in voices.table(plan):
        print(f"{relay.clock(time)}  scene {scene}  {who}: {say}   [take {take}, {cut[0]} to {cut[1]}]"
              + (f'\n        CHECK THE WORDS. Heard: "{heard}"' if heard is not None else ""))
    print("loudness {} LUFS, loudest peak {} dB".format(*voices.loudness(sound)))
    print(f"{sound.with_suffix('.mp3')} ({relay.clock(plan['frames'] / plan['fps'])} minutes), captions: {plan['build'] / 'captions.srt'}")


def ready(args):
    plan = film.load(args.film)
    film.complete(plan)
    return plan, voices.make(plan), pictures.prepare(plan)


def cmd_look(args):
    plan, _, found = ready(args)
    print(draw.look(plan, found, args.seconds))
    print(f"mouths, eyes and depth of every painting: {plan['build'] / 'check'}")


def cmd_film(args):
    plan, sound, found = ready(args)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    draw.draw(plan, found, sound, args.output, args.windows)
    return check.check(args.output, plan["frames"])


def main():
    parser = argparse.ArgumentParser(prog="toon_relay.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("prompts", help="everything that is still to make, ready to paste")
    p.add_argument("film")
    p.add_argument("--all", action="store_true", help="also what is already there")
    p.set_defaults(func=cmd_prompts)

    p = sub.add_parser("ask", help="a page for a second agent")
    p.add_argument("film")
    p.add_argument("what", choices=["script", "sound", "film"])
    p.add_argument("--video", help="the finished film, for: ask FILM.json film")
    p.set_defaults(func=cmd_ask)

    p = sub.add_parser("sound", help="the whole sound, without pictures")
    p.add_argument("film")
    p.set_defaults(func=cmd_sound)

    p = sub.add_parser("look", help="small pictures of the film")
    p.add_argument("film")
    p.add_argument("seconds", nargs="*", type=float, help="moments to look at. Without them: three from every scene")
    p.set_defaults(func=cmd_look)

    p = sub.add_parser("film", help="draw and join the film, then test it")
    p.add_argument("film")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--windows", type=int, default=min(4, max(1, (os.cpu_count() or 2) // 2)), help="scenes drawn at the same time")
    p.set_defaults(func=cmd_film)

    p = sub.add_parser("check", help="test a finished video")
    p.add_argument("video")
    p.set_defaults(func=lambda args: check.check(args.video))

    args = parser.parse_args()
    sys.exit(args.func(args) is False)


if __name__ == "__main__":
    main()
