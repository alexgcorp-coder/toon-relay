# The film file

`film.json` says everything about a film. The example is [`examples/who-is-there/film.json`](../examples/who-is-there/film.json).

## Files in the folder of a film

| Place | What |
|---|---|
| `script.md` | The script, for people and for the second agent |
| `film.json` | This file |
| `cast/WHO.png` | Characters, only used as an example for the picture tool |
| `pictures/NAME.png` | A painting |
| `pictures/NAME-talk.png` | The same painting, everybody who speaks has the mouth open |
| `pictures/NAME-blink.png` | The same painting, eyes closed |
| `pictures/NAME-POSE.png` | The same painting, for example with a raised arm |
| `pictures/NAME-half.png` | If you want: mouths half open |
| `pictures/NAME-depth.png` | If you want: your own depth map, white is near and black is far. Also for a pose: `NAME-POSE-depth.png` |
| `voices/TAKE.wav` | A recording with one or two speakers |
| `music/NAME.mp3`, `sounds/NAME.wav` | Music and effects |
| `prompts.md`, `relay/`, `build/` | Made by the tool. You can delete them |

Pictures can be PNG, JPG or WEBP. Sound can be WAV, MP3, M4A, FLAC or OGG.

## The film

| Field | What it does | If you leave it out |
|---|---|---|
| `scenes` | The scenes, in order | Required |
| `pictures` | The paintings, by name | Required |
| `cast` | Everybody who speaks or can be seen | Required for lines |
| `title` | Heading of the prompt page | The file name |
| `size` | Width and height in pixels, two even numbers: `[1080, 1920]`, `[1920, 1080]`, `[1080, 1080]` | `[1080, 1920]` |
| `fps` | Frames a second | `30` |
| `style` | How everything is drawn, repeated in every prompt | Left out |
| `music` | The tracks | No music |
| `pronounce` | How a voice should say a word: `{"Hugh": "Hyoo"}`. Captions keep the written word | Left out |
| `captions` | `false` for a film without captions | `true` |

## cast

`"owl": {"looks": "...", "voice": "Knox", "sounds": "Old man, warm deep voice, slow."}`

| Field | What it does |
|---|---|
| `looks` | What the character looks like, for its own picture |
| `voice` | Name of the voice in the voice tool |
| `sounds` | One sentence about the voice, repeated for every line |
| `colour` | Colour of the captions, for example `"#ffd98a"` |
| `short` | How prompts call the character. Without it: "the owl" |

A narrator is somebody in `cast` who is in no picture.

## pictures

| Field | What it does |
|---|---|
| `paint` | What we see. Characters and style are added for you |
| `who` | Who can be seen, **from left to right**, six at most. The tool needs this order to give everybody the right mouth |
| `poses` | Other positions, with a name of your choice: `{"wave": "the hedgehog holds the lantern up"}` |
| `use` | Other paintings to attach, for the same place or light |
| `light` | A lamp or a fire that flickers: `[x, y, size]` |
| `dust` | Specks in the air, `0` to `1` |
| `mouths`, `eyes` | Places by hand, if the tool finds the wrong ones: `"mouths": {"owl": [x, y, half width, half height]}`, `"eyes": [[...], [...]]` |

All places are parts of the picture: `[0.5, 0.5]` is the middle, `[0, 0]` the top left corner. The pictures in `build/check/` have a grid to read them from.

## scenes

| Field | What it does | If you leave it out |
|---|---|---|
| `picture` | Name of the painting | Required |
| `lines` | What is said | A quiet scene |
| `seconds` | Length of the scene | As long as its lines. A quiet scene needs it |
| `take` | The recording its lines are in | `"A"` |
| `from`, `to` | Where the camera starts and ends: `[x, y, zoom]`, or the name of somebody in the picture | A slow move towards the middle |
| `moves` | Changes of pose: `[{"at": 1.4, "pose": "wave"}, {"at": 3, "pose": "rest"}]` | Nobody changes the pose |
| `sounds` | Effects: `[{"name": "door", "at": 0.5, "level": -6}]`. Without `level`: `-8` | None |
| `title`, `subtitle` | Big letters over the picture | None |
| `fade` | `"in"`, `"out"` or `"both"`, from or to black | None |
| `captions` | `"top"` if faces are low in the picture | At the bottom |

## lines

| Field | What it does | If you leave it out |
|---|---|---|
| `who`, `say` | The speaker and the words. A `\|` sets a break in a long caption | Required |
| `mood` | Two or three words for the voice | Left out |
| `pause` | Extra seconds of quiet before the line | `0` |
| `at` | The exact second in the scene | One after the other, 0.35 seconds apart |
| `level` | Louder or softer, in dB | `0` |
| `take` | Another recording than the scene | The scene's |
| `cut` | Place in the recording by hand, `[start, end]` in seconds | Found by its words |

## music

| Field | What it does | If you leave it out |
|---|---|---|
| `name` | File name in `music/` | Required |
| `prompt` | Key, speed, instruments, mood | Left out |
| `scenes` | First and last scene, `[1, 8]` | The whole film |
| `level` | Loudness against the voices, in dB. Under speech it goes down another 8 | `-14` |
| `skip` | Seconds to leave out at the start of the track | `0` |
