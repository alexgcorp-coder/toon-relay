![Toon Relay by StarVisible. One painting, the same painting with an open mouth, with closed eyes, and its depth map become a film.](docs/banner.png)

# Toon Relay

Toon Relay turns an idea or a script into an animated film of 2 to 4 minutes. The pictures are paintings, and the editor makes them move: people talk and blink, heads turn a little, and the camera travels into the picture.

It is a skill for AI agents. Claude writes the script, makes the pictures in your browser and edits the film. Google Antigravity checks the script, listens to the sound and watches the result. You need a normal Google plan and no API keys. You can also do every step by hand.

![An owl on a branch and a hedgehog with a lantern talk at night](docs/demo.gif)

*The demo, without sound. [Here it is with sound](docs/demo.mp4). Its pictures and music are made in code, its voices with the open model [Ming 3.0](https://huggingface.co/inclusionAI/Ming-3.0-tts-0.5B).*

## How it works

```text
Your idea
   |
Script       Claude writes  >  Antigravity checks  >  you say yes
   |
Browser      pictures (Flow)  >  voices (AI Studio)  >  music (Gemini)
   |
Editor       sound  >  look  >  film            on your computer
   |
Last check   Antigravity listens and watches  >  you watch
```

| Step | Who | What happens |
|---|---|---|
| 1. Idea | You | A script, or only a few key points |
| 2. Script | Claude | Writes scenes and lines, and a file that describes the film |
| 3. Check | Antigravity, then **you** | Finds holes in the story. You say yes |
| 4. Sign in | **You** | Sign in to Google in your browser |
| 5. Pictures | Claude | Makes them in Google Flow. You say yes to the first one |
| 6. Voices and music | Claude | Google AI Studio and the Gemini app |
| 7. Sound | Editor, then Antigravity | Cuts and mixes the voices. Antigravity listens |
| 8. Film | Editor | Draws all scenes, joins them and measures the result |
| 9. Last look | Antigravity, then **you** | Watch it once with sound |

## How a painting talks

For a person who speaks you need one painting and two small edits of it: mouth open, eyes closed. The editor compares the pictures, and what is different must be the mouth or the eyes. So it knows where they are and whose they are.

- **Mouths** open as wide as the voice is loud. The editor makes the half-open ones itself, out of your painted open mouth. In a blink the eyelid comes down over the eye.
- **Poses:** with a third picture somebody can lift an arm. On a Mac the editor makes the drawings between the two.
- **Depth:** people are cut out of the painting and stand in front of the background when the camera moves.
- **Voices** are cut by their words. A speech checker on your computer finds every line in the recording, and tells you when a word is missing or wrong.
- **Music** gets quieter when somebody speaks. The film is as loud as YouTube plays it (-14 LUFS).
- **Tests** look for frozen pictures, sound that is too loud, and flashes that are dangerous for people with epilepsy.

## What you need

- A Mac. We tested on an M1 with 8 GB. Linux should work with simpler depth and poses, but we have not tried it. Windows does not work yet
- [Claude Code](https://claude.com/claude-code) with Claude in Chrome, or another agent that reads `SKILL.md` and can use a browser
- [Google Antigravity](https://antigravity.google) as the second agent. Without it, you or Claude do the checks
- A Google AI Plus or Pro plan for pictures and music. The voices in AI Studio are free
- Google Chrome, [FFmpeg](https://ffmpeg.org/download.html), [uv](https://docs.astral.sh/uv/) and [whisper.cpp](https://github.com/ggml-org/whisper.cpp)

With [Homebrew](https://brew.sh):

```bash
brew install ffmpeg uv whisper-cpp
```

The speech checker needs a model, 148 MB. This one is for English. For other languages take `ggml-base.bin`:

```bash
curl -L --create-dirs -o ~/.cache/toon-relay/ggml-base.en.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.en.bin
```

The editor runs on your computer and sends nothing over the internet. Only the browser work goes to Google.

## Install

| Agent | Command |
|---|---|
| Claude Code | `git clone https://github.com/alexgcorp-coder/toon-relay.git ~/.claude/skills/toon-relay` |
| Google Antigravity | `git clone https://github.com/alexgcorp-coder/toon-relay.git ~/.agents/skills/toon-relay` |

Then ask in plain words, for example: *"Use toon-relay to make a film of 2 minutes about a lighthouse that is afraid of the dark."*

## Try the demo

It takes about a minute and needs no Google account:

```bash
uv run examples/who-is-there/draw_pictures.py
uv run toon_relay.py film examples/who-is-there/film.json -o demo.mp4
```

## Use it by hand

Make a folder with your own `film.json`. All fields are explained in [docs/film-file.md](docs/film-file.md). Then:

```bash
uv run toon_relay.py prompts my-film/film.json
uv run toon_relay.py sound my-film/film.json
uv run toon_relay.py look my-film/film.json
uv run toon_relay.py film my-film/film.json -o film.mp4
```

`prompts` writes a page with everything to make in the browser, with a file name for each. [docs/browser.md](docs/browser.md) says how to make it, and what the daily limits are. `look` shows small pictures of the whole film in a few seconds. `film` draws it. If you change one scene, only that scene is drawn again.

## Good to know

- This is a moving picture book, not full animation. Nobody walks or runs. For a bigger movement, use a second pose or cut to another picture.
- A film of 2 minutes needs about 20 to 30 pictures, a film of 4 minutes about 40 to 70. That fits into the daily limits of a normal plan.
- Drawing takes a little longer than the film lasts: 70 seconds for one minute of film in 1080x1920 on our M1, and 7 minutes for a film of 4 minutes while other programs were busy.
- The drawings between two poses come out clean on painted pictures. On flat drawings they often do not. The editor notices that, leaves them out and tells you.
- Google limits automated use. Read its terms before you let an agent click for you, or paste the prompts by hand. Follow the rules of the platform where you post, too.
- Do not use faces, voices, characters or songs of other people without their permission.

## Tests

```bash
uv run --with numpy --with pillow python -m unittest discover tests
```

The tests draw their own small pictures and make a film with them. They check that every mouth belongs to the right person and opens step by step, that bad edits are refused, that lines are found by their words, that only changed scenes are drawn again, and the error messages.

## Who made this

I'm Alex Gincu. I run [StarVisible](https://starvisible.com), where I help small businesses get found on Google and named correctly by AI assistants. Toon Relay comes from making animated stories with two agents that check each other.

It is the sister of [Clip Relay](https://github.com/alexgcorp-coder/clip-relay). Clip Relay joins short video clips into a longer one, Toon Relay makes paintings move.

Found a problem or have an idea? [Open an issue](https://github.com/alexgcorp-coder/toon-relay/issues). You can also find me on [LinkedIn](https://www.linkedin.com/in/alexander-gincu).

## Licence

[MIT](LICENSE). You can use it, change it and share it, also for paid work. The StarVisible name and logo are not part of the licence.
