"""The hand-off to a second agent, such as Google Antigravity: a page that says what to check and where to write the answer."""
from .film import die, length, run, shape, wanted

RULES = """You are the second pair of eyes for this film. Change nothing, make nothing, post nothing. The only file you write is the answer.
"""
ANSWER = """
## Answer

Write it to `relay/{kind}-answer.md` in this folder. First line: `READY` or `NOT READY`. Then at most 12 points, the most important
first, each with its place, the problem and the exact fix. End with what you could not check. Do not praise.
"""
SCRIPT = """# Check this script

{rules}
Read `script.md` in this folder. {plan}

1. **Story.** Does somebody who knows nothing understand who wants what, and what is in the way? Does the end answer the beginning?
2. **Contradictions** between scenes: who knows what, where things are, day and night.
3. **Too full.** About 10 seconds hold one action and at most 23 spoken words. Name every scene that has more.
4. **Hard to paint or move:** crowds, hands that do fine work, writing in the picture, fast fights. Suggest a simpler picture.
5. **Lines that sound written.** Say them aloud. Give a shorter version.
6. **Care:** anything a child could copy and get hurt, real people, other people's characters or songs.
"""
SOUND = """# Listen to this sound

{rules}
Listen to `build/sound.mp3` in this folder from start to end. If you cannot really hear it, write that and stop.
Begin your answer with three things you hear that are not in the table (a breath, a noise, an instrument), with their times.

1. **Words:** is every line there, complete and right? Listen for swallowed ends, added words and names said in two ways.
2. **Voices:** does everybody keep the same voice, and does the feeling fit?
3. **Balance:** any line that is hard to understand, music that is too loud, sudden jumps.
4. **Pauses** that are too long or too short. Clicks, hiss, cut breaths.

| Time | Who | Line | Feeling |
|---|---|---|---|
{rows}
"""
FILM = """# Watch this film

{rules}
Watch `relay/film-small.mp4` in this folder from start to end, with sound. If you cannot really watch it, write that and stop.

1. **Story:** what happens, in three sentences, as somebody who sees it for the first time. What was unclear?
2. **Pictures:** faces that change or bend, extra fingers, things that jump, appear or melt, captions over a face.
3. **Movement:** mouths that move when somebody else speaks, a blink that smears, a camera that is too fast.
4. **Sound against picture:** a line that starts too early or too late, music that does not fit the moment.
5. **Pace:** the moments where you would skip.

| Time | Picture | Lines |
|---|---|---|
{rows}
"""


def clock(seconds):
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def ask(film, kind, video=None):
    """Writes the page for the second agent. Returns its path."""
    folder = film["home"] / "relay"
    folder.mkdir(exist_ok=True)
    if kind == "script":
        if not (film["home"] / "script.md").is_file():
            die("there is no script.md next to the film file. Write the script there first")
        paint = sum(i["part"] in ("Paintings", "Edits") for i in wanted(film))
        text = SCRIPT.format(rules=RULES, plan=f"The film will be about {clock(length(film))[:-2]} minutes long, with "
                             f"{len(film['scenes'])} scenes and {paint} pictures to make. {shape(film['size'])}")
    elif kind == "sound":
        rows = "\n".join(f"| {clock(s['first'] / film['fps'] + line['start'])} | {line['who']} | {line['say'].replace('|', ' ')} | {line.get('mood', '')} |"
                         for s in film["scenes"] for line in s["lines"])
        text = SOUND.format(rules=RULES, rows=rows)
    else:
        if not video:
            die("say which video: ask film.json film --video FILM.mp4")
        run("ffmpeg", "-v", "error", "-y", "-i", video, "-vf", "scale=540:-2", "-c:v", "libx264", "-crf", "28", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", folder / "film-small.mp4")
        rows = "\n".join(f"| {clock(s['first'] / film['fps'])} | {s['picture']} | {' / '.join(line['who'] + ': ' + line['say'].replace('|', ' ') for line in s['lines'])} |"
                         for s in film["scenes"])
        text = FILM.format(rules=RULES, rows=rows)
    page = folder / f"{kind}.md"
    page.write_text(text + ANSWER.format(kind=kind), encoding="utf-8")
    return page
