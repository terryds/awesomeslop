# about green: eight wonders

Eight wonders of the world in seventeen seconds. Each gets one bar of music, and on the four hits at the top of the bar it is built up the way a 3D artist builds a shot: Blender's default cube, then the scene in grey clay, then flat colour, then a photoreal final, overgrown with green.

## how it was made

- **The 3D.** [film/wonders.py](/a/022-eight-wonders/film/wonders.py) builds each wonder from boxes, cones, cylinders and spheres (stepped pyramid courses, the Colosseum's arcades, the Taj Mahal's dome, minarets and pool, Machu Picchu's terraces) and renders it headless in Blender 5.2 with EEVEE. The same script renders the default-cube shot, the clay stage (every material swapped for grey) and the flat-colour stage (every surface an unlit emission of its base colour).
- **The finals.** Blender on a small machine can't reach photoreal, so each wonder's own render went to GPT-Image-2.6 Sunburst as a reference, with a prompt for a photoreal golden-hour photograph of exactly the same shot: moss, vines, ferns and flowers, god rays, haze. Because the final starts from the render, the cut from flat colour to final lands on the same composition. All eight are in [film/finals/](/a/022-eight-wonders/film/finals/).
- **The cut.** [film/assemble.py](/a/022-eight-wonders/film/assemble.py) lays the stages on the hits of the music, measured from the track itself (four groups of four hits, played twice for eight wonders), and runs one slow push through clay, colour and final.
- **The music** is the track from the original reel, looped once.

## credit

The format, a default cube that builds up stage by stage into a finished render on the beat, comes from the "About Green" reel by [@ninesteak_](https://www.instagram.com/ninesteak_/) on Instagram. The music is the reel's own track; the wonders, the models and the images here are new.
