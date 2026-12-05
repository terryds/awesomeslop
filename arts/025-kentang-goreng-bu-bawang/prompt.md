Make a 30-second vertical "AI food people" drama in Bahasa Indonesia, Pixar-style 3D, where the characters speak their own lines. Use fal.ai for the images and the video.

THE STORY, four shots and a cliffhanger
1. A humble Indonesian kitchen. Bu Bawang (a woman with a red shallot for a head, green batik daster) is frying in a wok. Her husband Pak Kentang (a potato head, black moustache, singlet and sarong) lies under the stove fixing the green 3 kg gas cylinder: "Bu, bentar lagi beres nih!" The wok tips, the oil pours onto him ("Waduh!"), and he turns into a pile of french fries, right where he was lying.
2. She cries over the fries with their little potato daughter: "Gimana kita hidup tanpa Bapak, Nak..." She eats one without thinking. "Eh, bentar. Kok enak banget?!"
3. A night market. She sells cones of fries from a cart: "Kentang goreng! Anget-anget!" A banana-headed customer: "Enak pol, Bu!"
4. A glass tower with a giant box of fries on top. Inside, she is a CEO in a green blazer, and a lime-headed employee panics: "Bos! Ribuan order masuk, stok habis total!"
End on a "BERSAMBUNG..." card.

HOW
- Look up the real prices on fal first. Use the cheap models wherever they are good enough.
- Make a character sheet for each character (front and three-quarter view, plain background), then one 9:16 keyframe per shot with the sheets as reference images. Bu Bawang has adult proportions. No made-up text on walls.
- Talking clips: Veo 3.1 Lite image-to-video, 6 to 8 seconds each. Write each line into the prompt as: who says it, the emotion, "in Indonesian", the line. Add: no new characters, no subtitles, no on-screen text.
- The transformation shot: full Veo 3.1, first frame and last frame (edit the kitchen keyframe into the "after" picture: same camera, the fries pile with his singlet, sarong and moustache where he lay, her hands on her cheeks), and a second-by-second prompt. Only liquid oil pours from the wok. Her appearance never changes. One continuous shot, no cut.
- Before using a clip, look at one frame per second and transcribe the audio; redo what's wrong.
- Cut it with ffmpeg: clips in order with their own sound, a 2-second slow zoom on the tower still before the office, yellow subtitles with the script's text timed from the transcripts, the end card over the blurred last frame. Plain H.264 (yuv420p) so it plays on phones.
