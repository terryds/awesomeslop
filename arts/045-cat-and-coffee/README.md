# cat and coffee

A rainy night. A tired man at a laptop, a mug of coffee, a cat. It finally works, and he is overjoyed. The cat looks at the mug, then pushes it over in three small nudges, looking straight at you.

It works like a paper puppet theatre. GPT Image 2.6 drew the paper pieces, Claude Opus 5.6 wrote the code that moves them, and Blender's camera films it. No video model was used.

![the pieces, cut out](/a/045-cat-and-coffee/film/layers.jpg)

## how it was made

- **One picture first.** A single full drawing of the man, the cat and the desk set the style. Every other piece was made with that drawing as the reference, which is what keeps them looking like one film. The prompts are in [film/prompts](https://github.com/terryds/awesomeslop/tree/main/arts/045-cat-and-coffee/film/prompts), and [film/gen.py](/a/045-cat-and-coffee/film/gen.py) sends them. Nine images, about $0.51.
- **Cut out.** Most pieces were drawn on flat magenta. [film/cut.py](/a/045-cat-and-coffee/film/cut.py) removes it, including the magenta mixed into the soft edges, and splits the sheets into separate pictures. [film/prep.py](/a/045-cat-and-coffee/film/prep.py) turns those into puppet parts: heads that end at the chin, the cat's arm as its own piece, the loose drops of the splash. It also draws the rain and the puddle.
- **A stage with depth.** In [film/anim.py](/a/045-cat-and-coffee/film/anim.py) every piece is a flat, unlit card standing in a 3D room. When the camera moves, near cards slide faster than far ones. That is all the 3D there is.
- **The acting.** His expressions are three heads that are swapped, with a dip before and a bounce after; the panic is a separate drawing of his whole upper body. The cat's arm turns and stretches so that the paw stays on the mug. The splash is one drawing that shoots up and sags, plus eight drops thrown on their own paths.
- **Two speeds.** The characters change 12 times a second and the camera 24. The camera never stops, and two fast blurred whips hide the pose changes.
- **Sound.** Rain, whooshes, scrapes, the splash and the drips are synthesized in [film/sfx.sh](/a/045-cat-and-coffee/film/sfx.sh). There is no music.

## what is still rough

The cat's arm looks a little like rubber at full stretch, the coffee stops pouring while the puddle still grows, and one drop flies across the cat's face.

## about the prompt

The film was made in two rounds, five stills and then the movement. The prompt here puts both rounds, and the fixes between them, into one. The image files the scripts read are not in this folder, so new ones have to be generated first, and some cut positions in `prep.py` are measured on these exact drawings.
