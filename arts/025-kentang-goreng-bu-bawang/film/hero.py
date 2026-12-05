import os, sys
sys.path.insert(0, '/home/exedev/foodrama'); sys.path.insert(0, '/home/exedev/hachiko')
import drama as D, pipeline as P, finish as F
os.chdir('/home/exedev/foodrama'); st = D.st
if 'clip_c1y' not in st:
    r = P.fal('fal-ai/veo3.1/first-last-frame-to-video', {'first_frame_url': st['kf_k1'], 'last_frame_url': st['kf_k1end'], 'duration': '8s', 'aspect_ratio': '9:16', 'resolution': '720p', 'generate_audio': True,
        'prompt': "One continuous static wide shot in a small Indonesian kitchen; the camera never moves and never cuts. Two characters only: Bu Bawang (a woman with a red shallot head, green batik dress) at the stove, "
                  "and Pak Kentang (a man with a potato head and black moustache) lying on his back under the stove table fixing a green gas cylinder. "
                  "0-2s: Pak Kentang says cheerfully in Indonesian: \"Bu, bentar lagi beres nih!\" "
                  "2-4s: Bu Bawang's elbow knocks the wok; the wok tips and clear golden LIQUID cooking oil (only liquid oil, no food in the wok) pours down over the edge onto Pak Kentang below. He yelps: \"Waduh!\" "
                  "4-6s: Pak Kentang sizzles with a loud frying sound, his potato body turns golden-brown and crispy and then bursts with a cartoon POOF of white steam. "
                  "6-8s: the steam clears; exactly where he was lying there is now a pile of golden french fries with his singlet, sarong and moustache in it. Bu Bawang gasps with both hands on her cheeks. "
                  "Bu Bawang's appearance never changes: she never has a moustache and never transforms. Pak Kentang never stands up. Cartoon slapstick comedy, funny not scary, no blood. "
                  "Pixar-style 3D animation. Spoken dialogue only in Indonesian. Absolutely no subtitles, no captions, no on-screen text."})
    st['clip_c1y'] = r['video']['url']; P.dl(st['clip_c1y'], 'clip_c1y.mp4'); P.log('clip c1y'); D.save()
F.LINES = {'c1y': ["Bu, bentar lagi beres nih!", "Waduh!"], 'c2': F.LINES['c2'], 'c3': F.LINES['c3'], 'c4': F.LINES['c4']}
F.transcribe('c1y')
if len(st['tr_c1y']['words']) < 5: F.LINES['c1y'] = F.LINES['c1y'][:1]
F.ORDER = ['c1y', 'c2', 'c3', 'tower', 'c4', 'end']
F.edit(); os.replace('episode1.mp4', 'episode1_v5.mp4')
open('report5.txt', 'w').write(f"Scene 1 heard: \"{st['tr_c1y']['text']}\"")
