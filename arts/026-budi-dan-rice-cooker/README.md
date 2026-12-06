# budi dan rice cooker

A 32-second narrated stickman story in Bahasa Indonesia. Budi is stranded on an empty island. One thing survived with him: a rice cooker. Day one, he notices there is no socket. Day three, he gets creative: the pot catches rain, and the shiny lid signals ships. Day seven, a ship sees the flash.

"Kadang yang nyelamatin kamu bukan barangnya, tapi cara kamu memakainya." Sometimes what saves you isn't the thing, it's how you use it.

Everything is AI-generated: the pictures, the animation, the voice and the music.

## how it was made

It was made over a Discord chat with Claude, calling models on fal.ai. The script and the storyboard are in [film/](/a/026-budi-dan-rice-cooker/film/film.py).

- **One model sheet first.** Nano Banana 2 drew [Budi](/a/026-budi-dan-rice-cooker/film/sheets/budi.jpg) three times: neutral, shocked, and happy with the rice cooker. All stickmen look alike, so the red beanie and the yellow scarf are what make him the same character in every shot.
- **Five keyframes**, one per narration line, each generated with the sheet attached: [the island](/a/026-budi-dan-rice-cooker/film/keyframes/s1.jpg), [the plug](/a/026-budi-dan-rice-cooker/film/keyframes/s2.jpg), [the rain](/a/026-budi-dan-rice-cooker/film/keyframes/s3.jpg), [the ship](/a/026-budi-dan-rice-cooker/film/keyframes/s4.jpg), [the deck](/a/026-budi-dan-rice-cooker/film/keyframes/s5.jpg). All five were right the first time.
- **The voice comes before the video.** The narration is recorded and timed first, so each Veo 3.1 Lite clip is bought at the length its line needs: 6, 6, 8, 4 and 8 seconds. A stickman is a circle and five lines, so the cheap video model is enough.
- **The scarf.** In the first take of the last shot the prompt said the scarf "flutters in the sea breeze", and it grew into a ribbon across the whole frame. The second take says "his small scarf stays tucked under the blanket". Both takes: [film/scarf-before-after.jpg](/a/026-budi-dan-rice-cooker/film/scarf-before-after.jpg).
- **The cut** is ffmpeg ([film/film.py](/a/026-budi-dan-rice-cooker/film/film.py), driven by [film/storyboard.json](/a/026-budi-dan-rice-cooker/film/storyboard.json)): each shot starts on its line, captions break at commas and full stops, music sits under the voice.

It cost about $2.50 at fal's listed prices, plus $0.40 for the second take of the last shot.

## credit

The format (a stickman on painted backgrounds, a narrator, word-by-word captions) is a whole genre of short videos on Threads, Reels and TikTok. The character, the story and every picture here are new.
