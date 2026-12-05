# kentang goreng bu bawang

A 33-second episode of an Indonesian "food people" soap opera. Bu Bawang, a shallot, is frying. Her husband Pak Kentang, a potato, is under the stove fixing the gas. The wok tips, and he becomes french fries. She cries, tastes one ("Eh, bentar. Kok enak banget?!"), and a business is born. Then the stock runs out. Bersambung.

Everything is AI-generated, including the voices: the characters speak their Indonesian lines because Veo makes the audio together with the video.

## how it was made

It was made over a Discord chat with Claude, calling models on fal.ai. The scripts are in [film/](/a/025-kentang-goreng-bu-bawang/film/drama.py).

- **Model sheets first.** Nano Banana 2 drew a sheet per character: [Bu Bawang](/a/025-kentang-goreng-bu-bawang/film/sheets/bawang.jpg), [Pak Kentang](/a/025-kentang-goreng-bu-bawang/film/sheets/kentang.jpg), [Dik Kentang](/a/025-kentang-goreng-bu-bawang/film/sheets/anak.jpg) and [the in-laws](/a/025-kentang-goreng-bu-bawang/film/sheets/mertua.jpg), who are waiting for episode 2. Every keyframe was generated with the sheets attached. The keyframes are in [film/keyframes/](/a/025-kentang-goreng-bu-bawang/film/keyframes/k1.jpg).
- **The talking clips** are Veo 3.1 Lite, image-to-video, with the line written into the prompt. All three worked on the first try.
- **The transformation** did not. On Lite the fries appeared in the wrong place, then fries poured out of the wok instead of oil and Bu Bawang grew a moustache. It worked on the full Veo 3.1 with a [first frame](/a/025-kentang-goreng-bu-bawang/film/keyframes/k1.jpg) and a [last frame](/a/025-kentang-goreng-bu-bawang/film/keyframes/k1end.jpg) and a prompt timed second by second ([film/hero.py](/a/025-kentang-goreng-bu-bawang/film/hero.py)). The two results, one frame per second: [film/lite-vs-full.jpg](/a/025-kentang-goreng-bu-bawang/film/lite-vs-full.jpg).
- **Checks.** Every clip was looked at as a frame sheet and transcribed before it went into the cut. That caught a clip where a third potato nobody wrote walked in and took the close-up. That shot, with the in-laws, was cut, and the episode ends one scene earlier.
- **The cut** is ffmpeg ([film/finish.py](/a/025-kentang-goreng-bu-bawang/film/finish.py)): the clips with their own sound, a slow zoom on the tower still, yellow subtitles timed from the transcripts, and the BERSAMBUNG card.

It cost about $8 at fal's listed prices, failed attempts included.

## credit

The format and the story engine (an accident, "wait, he's delicious", a business, the stock runs out) come from a popcorn video by [@cherry.timun](https://www.tiktok.com/@cherry.timun) on TikTok. The characters, lines, setting and images here are new.
