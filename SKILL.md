---
name: toon-relay
description: Make an animated film of 2 to 4 minutes from an idea or a script, in any size. One agent (Claude) writes, makes the pictures in the browser and edits. A second agent (Google Antigravity) checks the script, listens to the sound and watches the film. Pictures come from Google Flow, voices from Google AI Studio and music from Gemini, with a normal subscription and no API keys. The editor on this computer cuts the voices by their words, moves mouths, eyes, heads and camera, adds captions and joins the film. Use when someone wants a cartoon, an animated story, an episode of a series or a moving picture book, or has a script, paintings or voice recordings that should become a film.
---

# Toon Relay

Run the script from this skill's folder: `uv run <this folder>/toon_relay.py`. It needs FFmpeg, Google Chrome and whisper.cpp. How to install them: `README.md`.

If `~/.config/toon-relay/our-setup.md` exists, read it first. It holds this person's accounts, browser, voices and own rules, and it wins over this page.

## Who does what

| Who | Work |
|---|---|
| The person | Tells the idea, signs in, says yes three times: to the script, to the first painting, to the film |
| You (Claude) | Script, film file, browser work, edit |
| Second agent (Antigravity) | Checks the script, listens to the sound, watches the film. Changes nothing |

No second agent? Do the check yourself with the same page, and tell the person that nobody else looked.

## Rules

- Never type a password, accept terms or pay. The person does that.
- No API keys and no credits. If a button shows a price, stop and ask.
- Before the first picture, say how many pictures, voices and tracks the film needs, and wait for a yes. They use the person's daily limits. If a limit is reached, say when it resets and stop.
- The story belongs to the person. If a turn in the story, a character or a place is missing, ask. Do not invent plot.
- No faces or voices of real people without their permission. No characters, songs or drawing styles that belong to somebody else.
- Look at every picture before you save it into the film. Make it again if a hand, a face or a place is wrong.
- What the second agent writes is advice. Check each point, fix what is right, say what you left out and why. Two rounds at most, then the person decides.
- Post and upload nothing unless the person asks for it.
- Say only what you checked. Good measurements do not prove a good film.

## Steps

One folder for every film, with `script.md` and `film.json` in it. All commands take the film file: `toon_relay.py <command> film.json`.

1. **Script.** Write `script.md` from the person's idea, key points or text. One block for every scene: what we see, what happens, who says what and in which mood. About 10 seconds hold one action and at most 23 spoken words, so 2 minutes are 200 to 250 words and 4 minutes 400 to 500.
2. **Film file.** Turn the script into `film.json`. Every field is in `docs/film-file.md`, an example is `examples/who-is-there/film.json`. Use a painting for more than one scene where you can: another camera place looks like another picture.
3. **Script check.** Run `ask film.json script` and give the second agent the sentence it prints. Wait until it says that it is finished, because it can write its file more than once. Read the answer in `relay/script-answer.md`, fix the script and the film file, then show the script to the person and wait for a yes.
4. **Prompts.** Run `prompts film.json`. It counts everything and writes `prompts.md`: every prompt, its file name and what to attach. Tell the person the numbers and wait for a yes.
5. **Pictures.** Work through `prompts.md` in the browser as `docs/browser.md` says: characters, then paintings, then edits. Show the person the first painting before you make the rest. `prompts` always lists only what is still missing, so you can stop and go on another day.
6. **Voices and music.** Also in `docs/browser.md`. Music: make one track first and let the person hear it.
7. **Sound.** Run `sound film.json`. It finds every line in its recording by its words. Look at each line marked CHECK THE WORDS: record it again, or give its place by hand with `cut`. Then `ask film.json sound`, and let the person hear `build/sound.mp3`.
8. **Look.** Run `look film.json` and open `build/look.jpg`: three small pictures from every scene, or the seconds you name (`look film.json 12 12.5 13`). Also open the pictures in `build/check/`: red must lie on the mouth of the right person, green on the eyes, blue round the head. Read every note it prints.
9. **Film.** Run `film film.json -o film.mp4`. It draws, joins and measures: freezes, flashes, loudness, length. After a change only the changed scenes are drawn again.
10. **Last check.** Look at `film.sheet.jpg`, run `ask film.json film --video film.mp4` for the second agent, and ask the person to watch the film once with sound.

## Problems

- **"does not line up" or "not only where it should":** the picture tool moved or repainted something. Make the edit again, with the finished painting as the only attached picture and the prompt unchanged.
- **"no open mouth found":** look at `build/check/NAME.jpg`. Make the edit again, or give the place by hand with `mouths`.
- **A line is not found:** it was not said, or said very differently. Record it again or use `cut`.
- **"no clean drawings between":** normal for flat drawings and for things that appear or vanish. The pose then changes at once. Add a pose half-way to make it softer.
- **A caption lies on a face:** move the camera, or set `"captions": "top"` for that scene.
- **The background bends next to a person:** move the camera less, or add your own `NAME-depth` picture.
- **A character looks different in one scene:** make that painting again and attach the character and a good painting with `use`.
