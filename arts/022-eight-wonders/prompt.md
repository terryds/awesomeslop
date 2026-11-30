Make a 17-second vertical video (1080 × 1920, 24 fps) called "about green: eight wonders": eight wonders of the world, each one built up on the beat the way a 3D artist builds a shot in Blender.

THE FORMAT
Every wonder gets one bar of music, which opens with four quick hits. On each hit the shot moves one stage further:
1. Blender's default cube: the grey cube with its orange selection outline on the dark viewport grid, red and green axis lines.
2. Clay: the wonder's whole scene in plain grey, soft studio light, grey world.
3. Flat colour: the same shot unlit, every surface just its base colour, like Blender's material preview.
4. The final: a photoreal, cinematic version of exactly the same shot, held for the rest of the bar.
One slow camera push runs through clay, colour and the final, so it reads as a single shot being built up.

THE WONDERS, in this order: the Pyramids of Giza, the Great Wall of China, Petra, Christ the Redeemer, the Colosseum, Chichén Itzá, the Taj Mahal, Machu Picchu. Each one is being reclaimed by green: moss on the stone, vines, ferns, trees, wildflowers.

HOW
- Build every wonder from primitives in one Python file and render it headless in Blender (EEVEE), front-lit, each with its own camera. The clay and colour stages are the same scene with the materials swapped.
- For each final, give the wonder's own Blender render to GPT-Image-2.6 Sunburst as the reference image and ask for a breathtaking photoreal photograph with exactly the same composition: golden-hour light, god rays, light haze, lush vivid greenery and blooming flowers, rich colour, shallow depth of field, no text or people.
- Music: generate an instrumental with ElevenLabs Music at 112 BPM, 4/4, where every bar opens with four sharp staccato hits on eighth notes and then breathes with a soft pad. Put the cuts on that grid.
