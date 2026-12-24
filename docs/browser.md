# Pictures, voices and music in the browser

Everything here works with a Google AI Plus or Pro plan and without API keys. We checked menus and limits on 24 December 2026. They change, so trust the page in front of you more than this one.

`prompts.md` has every prompt, the pictures to attach and the file name to save it as. Work from top to bottom.

**Before you start**
- The person signs in and accepts Google's terms. Never type a password for them.
- Google limits automated use. Read the [terms](https://policies.google.com/terms) before an agent clicks for you, go slowly, or paste the prompts by hand. The result is the same.
- Work in one browser window and keep the tab in front. Flow stops working on a picture when its tab is in the background.

## Pictures: Google Flow

[labs.google/flow](https://labs.google/flow), one project for every film.

1. Choose **Image**, not Video, and the shape of the film (`9:16`, `16:9` or `1:1`).
2. Choose the model **Nano Banana 3**, size **2K**, one picture at a time. The menu must say **0 credits**.
3. **Characters first.** Make each one until it is right. Rename it to its file name, for example `owl`.
4. **Paintings.** Press **+** and add the characters named under "Attach". Paste the prompt. Look at the result at full size: hands, eyes, letters on signs, the right number of people. Show the first painting to the person before you go on.
5. **Edits.** Add the finished painting, and only that one. Paste the prompt without changing it. An edit is good if you can flip between the two pictures and only the mouth, the eyes or the arm changes.
6. **Download** every picture in 2K. Move it out of the Downloads folder at once and give it the name from `prompts.md`, before you download the next one. Run `prompts film.json` again to see what is missing.

Never press Animate or Video. Those cost credits, and this film does not need them.

| Daily limit in Flow (Plus and Pro) | Pictures |
|---|---|
| Nano Banana 3, 2K | 75 |
| Nano Banana 3, 1K | 150 |
| Nano Banana 2.1 and 2 Lite together | 1,000 |
| Make a 1K picture larger, to 2K | 500 |

The limit starts again 24 hours after your first picture with that model. Pictures that failed do not count. Google's own page: [Flow limits](https://support.google.com/flow/answer/16729550).

A film of 2 minutes needs about 20 to 30 pictures, a film of 4 minutes about 40 to 70. Every painting with people who speak needs two edits: mouth open and eyes closed.

## Voices: Google AI Studio

[aistudio.google.com/generate-speech](https://aistudio.google.com/generate-speech). Free as long as no API key is chosen. On the free level Google may use what you type to improve its products, so keep private things out of it.

1. Model: the newest **Flash TTS** (Gemini 3.8 when we checked). Temperature about 0.85. Filler words off.
2. One heading under "Voices" in `prompts.md` is one recording. It can have **two speakers at most**. More people? Give some scenes another `take` in the film file.
3. Choose the voice of each speaker as listed under "Speakers", and never change it during the film.
4. For every block: choose the speaker, type the note (in *italics*) into the note field of the block and press Enter, then paste the text.
5. Run it, listen once, download the audio and save it under the name from `prompts.md`.

What works well:
- **One fixed sentence for every character**, plus two or three words for the mood. That is how `prompts.md` writes the notes. Long notes change the voice.
- Do not ask for "whispering" or "breathy". It makes hiss.
- Write a name the way it sounds if the voice says it wrong: `pronounce` in the film file does this for you.
- `<short pause>` only where a pause belongs.

A mistake in one line? Record the whole take again, or only that line as a new take.

## Music: Lyria in the Gemini app

[gemini.google.com](https://gemini.google.com), a new chat for every track. You must be 18 or older.

1. Choose the model **Pro**, then **Upload & tools** > **Create music**.
2. Length: short (about 1 minute) or full (2 to 3 minutes). Choose **no vocals**.
3. Paste the prompt. Make one track first and let the person hear it before you make the rest.
4. Download the **audio only (MP3)** file.

What works well:
- Say key, speed, instruments and mood. For music under voices also: no drums, no deep bass, gaps for people talking. `prompts.md` adds the last part by itself.
- Use the same key and the same small tune in every track, then the film sounds like one piece.
- Read Google's terms before you use a track in an advertisement.

## Sounds

Doors, rain, steps: use sounds you recorded, or a library whose licence allows your use. Save them in `sounds/`.

## The second agent

`ask film.json script`, `sound` or `film` writes a page into `relay/` and prints one sentence. Open the film's folder in Google Antigravity, paste the sentence, and wait for the file `relay/...-answer.md`. Antigravity can listen to an MP3 and watch an MP4 from the folder. In our tests it could not upload to Google's pages or download from them, so the browser work stays with Claude or with you.
