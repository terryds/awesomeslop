# hachikō

A 45-second vertical history short about Hachikō, the Akita who met Professor Hidesaburō Ueno at Shibuya Station every evening, and kept coming back for nearly ten years after the professor died at work in 1925. Seven hand-inked anime shots, each animated with its own camera move, under a narrator, a quiet piano score and word-by-word captions.

## how it was made

Everything ran through one script, [film/pipeline.py](/a/023-hachiko/film/pipeline.py), calling models on fal.ai:

- **Model sheets first.** Nano Banana 2.1 drew a sheet for each character: [Hachi](/a/023-hachiko/film/sheets/hachi.jpg), with his droopy left ear, and [Professor Ueno](/a/023-hachiko/film/sheets/prof.jpg). Every keyframe after that was generated with the sheets as reference images. That's what keeps the dog the same dog across all seven shots.
- **Seven keyframes**, one per line of narration, all in [film/keyframes/](/a/023-hachiko/film/keyframes/).
- **Animation.** Each keyframe went to Kling v4 image-to-video for 5 seconds, with the camera move written into the prompt: a dolly back from his face, a push-in, a tracking shot, a low dog's-eye view in a crowd, a pull-back through a station window, a slow arc around the statue, a crane up into the snow.
- **Sound.** ElevenLabs v3 read the narration. ElevenLabs Scribe transcribed it again to get the time of every word, and those times drive the captions and the cuts. ElevenLabs Music wrote the score.
- **The cut** is ffmpeg. Each shot starts on its line, joined with short crossfades (each clip runs a crossfade longer than its slot, so the picture never drifts from the voice). Captions are three words at a time with the spoken word in yellow. It ends on a title card and a fade to black.

The first cut had two bugs. It was encoded as H.264 4:4:4, which phones won't play, and it ignored the crossfade overlap, so the picture finished two seconds before the last line. Both are fixed in the script.

## the story

The dates are real: Hachi came to the professor as a puppy in 1924, the professor died in May 1925, the bronze statue at Shibuya was unveiled in 1934 while Hachi was still alive and still waiting, and Hachi died in March 1935.

## credit

The format, a short inked anime history story with camera moves and word-by-word captions, comes from [Zelva](https://www.youtube.com/@ZelvaStudio)'s shorts on YouTube. The story, the images and the sound here are new.
