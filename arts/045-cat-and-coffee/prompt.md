Make an 8-second vertical cartoon (1080 × 1920, 24 fps) as paper cutout animation: AI-drawn pictures on flat cards inside a 3D Blender scene, moved entirely by code. Do not use a video model.

THE GAG: a rainy night in a cozy small room. A lanky, tired man with messy dark-teal hair and a big round nose works on a laptop. Next to him sits a chubby cream-and-brown cat with a deadpan stare, and a full mug of coffee. It finally works: he is overjoyed. The cat looks at the mug. Slowly, in small nudges, without any remorse, it pushes the mug over. Coffee bursts out of the laptop, he grabs his hair in horror, and the cat does not care.

THE DRAWINGS (GPT Image): first ONE full picture of the scene that sets the style: flat hand-drawn cartoon, slightly wobbly dark plum outlines, simple colour fills with one soft shadow tone, light gouache paper texture, deep teal, plum, warm amber and cream. Then every piece separately, with that picture as the reference: the empty room, the desk from above, the man's body without a head, four heads that differ only in expression (tired, eyes closed, overjoyed, horrified), the full panic pose, three cat poses (front, glancing at the mug, pushing), the props, and the splash with the tipped mug. Put the pieces on flat pure magenta, then remove it and save each one as a transparent PNG. Original characters, no text, no logos.

THE SET: stand each piece up as a flat card in Blender at its own depth, the window far back, then the man, the laptop, the mug and the cat, with a plant and books close to the lens, so that a moving camera gives real parallax. Unlit materials, so the drawings keep their own colours. Soft shadows under everything that touches the desk.

THE ACTING: swap the head card for each expression and sell it with a small dip before and a squash and stretch after. Make the cat's arm its own piece, aimed so that the paw stays on the mug. When a pose changes, keep one point fixed (his chin, the cat's hip) so nothing jumps. Pop the splash up, stretch it, let it sag, and throw a few separate drops. Change poses 12 times a second but move the camera on every frame.

THE CAMERA never stops: fly in past the plant and books, push in on his joy, whip to the cat, lean in on the slow push, whip back for the splash, then a slow push on his panic. Use motion blur in the whips and let them hide the pose changes.

THE SOUND: rain, whooshes, the mug scraping, the splash, a few drips, synthesized with ffmpeg. No music.

STILLS FIRST: render five stills from the real scene and stop for my OK. Then render a tiny, rough version of the whole film, look at it as contact sheets, fix what is wrong (gaps at the edge of the backdrop, a seam at the neck, a paw that misses the mug), and only then render the full size. Encode H.264, yuv420p, with sound.
