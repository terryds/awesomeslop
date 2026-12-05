#!/usr/bin/env python3
"""Kentang Goreng Bu Bawang, ep.1: character sheets -> keyframes -> Veo 3.1 Lite clips with Indonesian dialogue. Resumable."""
import json, os, sys, concurrent.futures as cf
sys.path.insert(0, '/home/exedev/hachiko'); import pipeline as P
os.chdir('/home/exedev/foodrama')
STATE = 'state.json'; st = json.load(open(STATE)) if os.path.exists(STATE) else {}
def save(): json.dump(st, open(STATE, 'w'), indent=1)
IMG, IMG_EDIT, VID = 'fal-ai/nano-banana-2', 'fal-ai/nano-banana-2/edit', 'fal-ai/veo3.1/lite/image-to-video'
STYLE = ("Pixar-style 3D animated film still, high-quality CGI render, soft cinematic lighting, expressive cartoon faces, "
         "detailed textures, shallow depth of field. Indonesian setting. No text, no subtitles, no watermark.")
CH = {
 'bawang': "Bu Bawang: a woman whose head is a large shiny red-purple shallot (bawang merah) with papery skin and a little dried stem tuft on top, "
           "big expressive eyes, rosy cheeks, small gold hoop earrings, slim human body, wearing a green batik daster house dress.",
 'kentang': "Pak Kentang: a chubby man whose head is a big brown potato with a few potato eyes/dimples, thick black moustache, friendly face, "
            "wearing a white singlet and a checkered sarong.",
 'anak': "Dik Kentang: a small child (about 6) whose head is a tiny round baby potato, big teary eyes, two little hair sprouts tied with a pink ribbon, wearing a pink dress.",
 'mertua': "An elderly potato couple: the grandfather has a wrinkled old potato head, round glasses, white moustache, a black peci cap and a cream koko shirt, holding a cane; "
           "the grandmother has a wrinkled old potato head, grey hair bun, glasses, a brown batik kebaya, clutching a small floral handbag.",
}
SHEETS = {k: f"Character model sheet on a plain light grey studio background, full body, front view and three-quarter view side by side, consistent design. {v} {STYLE}" for k, v in CH.items()}
KF = {  # id: (refs, prompt)
 'k1': (['bawang', 'kentang'], "A humble Indonesian home kitchen with tiled walls. Bu Bawang stands at a gas stove frying in a big wok of hot oil. Pak Kentang lies on his back on the floor "
        "under the stove table, cheerfully fixing a small green 3kg LPG gas cylinder with a wrench. Wide shot showing both."),
 'k2': (['bawang', 'anak'], "The same kitchen, later. On the kitchen table is a big steaming pile of golden french fries. Bu Bawang and little Dik Kentang stand beside it crying, "
        "tears streaming, Bu Bawang holding one french fry in her hand. Medium shot."),
 'k3': (['bawang'], "A lively Indonesian night market (pasar malam) with string lights and colourful tents at dusk. Bu Bawang, now wearing a yellow polo shirt and apron, proudly sells paper cones of french fries "
        "from a small wooden cart stall. A tall muscular man whose head is a yellow banana, in a white t-shirt, is the customer, happily holding a cone of fries."),
 'k4a': ([], "Low-angle exterior shot of a tall modern glass office tower in Jakarta on a sunny day, with a giant red-and-white carton of golden french fries as the logo sculpture on top of the building. No characters."),
 'k4b': (['bawang'], "A sleek modern glass office. Bu Bawang, now a rich CEO in an emerald green blazer with gold buttons, sits at a white desk with a small bowl holding the last few french fries. "
         "Beside her stands a panicking employee whose head is a green lime (jeruk nipis), wearing glasses and a dark suit, holding a tablet."),
 'k5': (['bawang', 'mertua'], "The same modern glass office. In the foreground Bu Bawang, a CEO in an emerald green blazer, turns from her desk. In the open glass doorway behind her stand the elderly potato couple, "
        "looking worried and polite. Medium-wide shot."),
}
CLIPS = {  # id: (keyframe, duration, prompt)
 'c1': ('k1', '6s', "Pak Kentang, under the stove, says cheerfully in Indonesian: \"Bu, bentar lagi beres nih!\" Bu Bawang turns, her elbow bumps the wok and it tips over the edge; hot oil pours down, "
        "a huge burst of white steam with a loud sizzle fills the frame. When the steam clears, a pile of golden french fries lies on the floor where he was. Bu Bawang gasps, hands on her cheeks. Slapstick cartoon comedy."),
 'c2': ('k2', '8s', "Bu Bawang sobs dramatically and says in Indonesian, crying: \"Gimana kita hidup tanpa Bapak, Nak...\" Still sobbing, she absent-mindedly bites the french fry in her hand. She freezes, "
        "her eyes go wide, she stops crying and says in Indonesian, amazed: \"Eh, bentar. Kok enak banget?!\" The little potato girl stops crying and looks up at her. Slow push-in on Bu Bawang's face."),
 'c3': ('k3', '6s', "Bu Bawang waves a cone of fries and shouts happily in Indonesian like a market seller: \"Kentang goreng! Anget-anget!\" The banana man eats a fry, his eyes light up and he says in Indonesian, "
        "delighted: \"Enak pol, Bu!\" Lively night market crowd noise. Gentle handheld camera."),
 'c4': ('k4b', '6s', "The lime employee says in Indonesian, panicking, pointing at the tablet: \"Bos! Ribuan order masuk, stok habis total!\" Bu Bawang looks down at the last few fries in the bowl, worried, biting her lip. Slow push-in."),
 'c5': ('k5', '8s', "The elderly potato grandfather says in Indonesian, worried and polite: \"Nak, anak kami sudah berminggu-minggu nggak bisa ditelepon.\" Bu Bawang looks at them, then slowly turns her face to the camera "
        "with a sly, wicked smirk and says quietly in Indonesian: \"Besok pagi... stok aman.\" Dramatic slow zoom into her smirking face, ominous sting."),
}
def step_sheets():
    def one(k):
        if 'sh_' + k in st: return
        r = P.fal(IMG, {'prompt': SHEETS[k], 'aspect_ratio': '16:9', 'resolution': '1K'}); st['sh_' + k] = r['images'][0]['url']; P.dl(st['sh_' + k], f'sh_{k}.png'); P.log('sheet', k)
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(one, SHEETS)); save()
def step_keyframes():
    def one(k):
        if 'kf_' + k in st: return
        refs, prompt = KF[k]
        desc = ' '.join(CH[r] for r in refs)
        if refs:
            r = P.fal(IMG_EDIT, {'prompt': f"Using the character designs from the reference sheets exactly, create one vertical film frame. {prompt} Characters: {desc} {STYLE}",
                                 'image_urls': [st['sh_' + x] for x in refs], 'aspect_ratio': '9:16', 'resolution': '1K'})
        else:
            r = P.fal(IMG, {'prompt': f"{prompt} {STYLE}", 'aspect_ratio': '9:16', 'resolution': '1K'})
        st['kf_' + k] = r['images'][0]['url']; P.dl(st['kf_' + k], f'kf_{k}.png'); P.log('keyframe', k); save()
    with cf.ThreadPoolExecutor(6) as ex: list(ex.map(one, KF))
def clip(cid, model=VID, tag=''):
    key = f'clip_{cid}{tag}'
    if key in st: return
    kf, dur, prompt = CLIPS[cid]
    r = P.fal(model, {'image_url': st['kf_' + kf], 'prompt': prompt + " Pixar-style 3D animation. Spoken dialogue only in Indonesian (Bahasa Indonesia). No subtitles, no captions, no on-screen text.",
                      'duration': dur, 'aspect_ratio': '9:16', 'resolution': '720p', 'generate_audio': True})
    st[key] = r['video']['url']; P.dl(st[key], f'{key}.mp4'); P.log('clip', key); save()
if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'images': step_sheets(); step_keyframes()
    elif a[0] == 'clip': clip(a[1], *(a[2:]))
    elif a[0] == 'clips':
        with cf.ThreadPoolExecutor(5) as ex: list(ex.map(clip, a[1:] or list(CLIPS)))
