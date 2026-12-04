# lake shrine

A small shrine on a rocky point by a mountain lake, through one year: spring blossom, summer fireflies, autumn leaves, winter snow, each season a day and then a night, in thirty-two seconds that loop. Under the picture, the Python that draws it scrolls by, highlighting whatever is drawing the season's effect right now.

## how it was made

- **One file draws everything.** [film/shrine.py](/a/024-lake-shrine/film/shrine.py) is about 400 lines of numpy: `scene(t)` returns one 180 × 200 frame for a time `t`. The shrine, torii and lanterns are hand-placed pixel sprites; the peaks are faceted and fade into haze; the tree is built from tiered clumps lit from the upper left; the lake mirrors it all with broken ripples and a moon path. Each season has its own small palette, and day eases into night and back.
- **The reel.** [film/film.py](/a/024-lake-shrine/film/film.py) scales the scene up on top and draws the editor underneath from `shrine.py`'s own source, moving a highlight through the function that is drawing the current effect: the tree, the moon, the lake, the fireflies, the falling leaves, the lanterns, the snowcaps.
- **Two rounds.** A first version by Claude Opus looked messy next to the reference: flat fills, a tree made of balls, too much going on. Claude Fable 5.2 then rewrote the scene from scratch, comparing its own stills to the reference over four rounds before rendering.
- **The music** is a calm lo-fi chiptune generated with ElevenLabs Music.

## credit

The format, a pixel-art scene drawn by Python with its code running beneath it, comes from the "winter & spring" reel by [@dwcminh.ascii](https://www.instagram.com/dwcminh.ascii/) on Instagram. The shrine, the lake and the code here are new.
