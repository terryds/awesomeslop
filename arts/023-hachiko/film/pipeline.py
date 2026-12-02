#!/usr/bin/env python3
"""Hachiko test short: fal.ai pipeline (refs -> keyframes -> Kling clips -> VO + music -> ffmpeg edit). Resumable: skips finished steps."""
import json, os, subprocess, sys, time, urllib.request, concurrent.futures as cf
W = os.path.dirname(os.path.abspath(__file__)); os.chdir(W)
KEY = open(os.path.expanduser('~/.config/fal/key')).read().strip()
STATE = 'state.json'; st = json.load(open(STATE)) if os.path.exists(STATE) else {}
def save(): json.dump(st, open(STATE, 'w'), indent=1)
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)

def req(url, data=None, method=None):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, method=method or ('POST' if data is not None else 'GET'),
                               headers={'Authorization': 'Key ' + KEY, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(r, timeout=120) as f: return json.load(f)

def fal(endpoint, args, timeout=1500):
    sub = req('https://queue.fal.run/' + endpoint, args)
    t0 = time.time()
    while True:
        time.sleep(4)
        s = req(sub['status_url'])
        if s.get('status') == 'COMPLETED': break
        if time.time() - t0 > timeout: raise RuntimeError(f'{endpoint} timed out')
    return req(sub['response_url'])

def dl(url, path):
    urllib.request.urlretrieve(url, path); return path

STYLE = ("Hand-inked 2D anime film still. Thick, confident black ink linework, flat cel shading on characters, "
         "soft painterly gouache backgrounds, warm cinematic lighting, subtle film grain, rich muted palette. "
         "1920s Tokyo, Taisho-era Japan. No text, no logos, no watermarks.")
HACHI = ("Hachi: a large cream-white Akita dog, thick fluffy coat, curled tail over his back, dark gentle eyes, "
         "and a distinctive LEFT ear that droops down while the right ear stands up.")
PROF = ("Professor Ueno: a kind Japanese man in his early 50s, round wire glasses, short neat grey-black hair, small moustache, "
        "dark three-piece suit with a bowler hat outdoors.")

REFS = {
 'hachi_sheet': f"Character model sheet. {HACHI} Show the same dog four times on a plain warm paper background: side view standing, "
                f"front view sitting, three-quarter view walking, and a close-up of the face. Consistent design in every pose. {STYLE}",
 'prof_sheet': f"Character model sheet. {PROF} Show the same man three times on a plain warm paper background: front view, side view, "
               f"and a smiling close-up of his face. Consistent design. {STYLE}",
}
# (id, uses prof, keyframe prompt, camera/motion prompt for video)
SHOTS = [
 ('s1', False, f"Close-up of old Hachi, now grey around the muzzle, sitting in falling snow at the entrance of an old wooden 1930s Shibuya train station, "
              f"looking hopefully toward the platform, a steam train blurred behind him, evening lamplight. {HACHI}",
  "Slow cinematic dolly back from the close-up to reveal the snowy station entrance and commuters hurrying past; snow falls; the dog keeps watching the platform, ears twitching."),
 ('s2', True, f"Warm cozy interior of a 1920s Japanese home: Professor Ueno kneeling on tatami, laughing as he lifts a tiny fluffy cream Akita puppy "
              f"with one droopy left ear, golden afternoon sunlight through shoji screens.",
  "Gentle push-in toward the professor and the puppy; the puppy licks his chin, he laughs; dust motes drift in the sunlight."),
 ('s3', True, f"Morning street in 1920s Tokyo, low angle from behind: Professor Ueno in suit and bowler hat walking toward the wooden Shibuya station, "
              f"young adult Hachi trotting happily at his side, tail curled, soft morning mist, trams and pedestrians.",
  "Smooth tracking shot following behind the professor and the dog as they walk toward the station; the dog looks up at him; mist and people move past."),
 ('s4', False, f"Low dog's-eye view on a crowded evening train platform: commuters' legs and coats streaming past from an arrived train, and young Hachi "
               f"in the middle of the crowd looking up, searching every face, warm platform lamps, steam.",
  "Handheld low-angle shot; commuters stream past the camera on both sides; the dog turns his head searching, hopeful then confused; steam drifts."),
 ('s5', False, f"Hachi sitting alone at the station entrance seen through a station window from inside, cherry blossom petals blowing outside, "
               f"the window frame and a ticket booth in the foreground.",
  "Camera pulls slowly backward through the station window from outside to inside, revealing the wooden window frame and ticket booth; cherry blossom petals swirl outside around the waiting dog."),
 ('s6', False, f"Winter day at Shibuya station: a bronze statue of an Akita on a stone pedestal, and the real elderly Hachi lying beside it, "
               f"commuters kneeling to offer him food, a child petting him, gentle snow.",
  "Slow arc around the statue and the old dog as commuters gently pet him; snow drifts; the dog slowly wags his tail."),
 ('s7', False, f"Night, deep snow at the empty station entrance under a single warm lamp: very old Hachi lying peacefully curled in the snow, "
               f"eyes closed, a faint warm light glowing from the station doorway.",
  "Very slow crane up and pull back from the sleeping dog under the lamp; snow falls softly; the light in the doorway gently brightens."),
]
VO = [  # (shot, narration line)
 ('s1', "This dog waited at the same train station… for almost ten years."),
 ('s2', "In 1924, Professor Ueno brought home an Akita puppy named Hachi."),
 ('s3', "Every morning, Hachi walked him to Shibuya Station."),
 ('s4', "Every evening, he was there waiting. Then one day in 1925, the professor never got off the train."),
 ('s5', "Hachi came back the next day. And the next. Through rain and snow, for nearly ten years."),
 ('s6', "Strangers began to feed him. In 1934, the city built him a statue… while he was still waiting."),
 ('s7', "In 1935, Hachi finally went to join him."),
]

def step_refs():
    def one(k):
        if k in st: return
        r = fal('google/nano-banana-2.1', {'prompt': REFS[k], 'aspect_ratio': '16:9', 'resolution': '2K'})
        st[k] = r['images'][0]['url']; dl(st[k], k + '.png'); log('ref', k)
    with cf.ThreadPoolExecutor(2) as ex: list(ex.map(one, REFS))
    save()

def step_keyframes():
    def one(s):
        sid, prof, prompt, _ = s
        if 'kf_' + sid in st: return
        refs = [st['hachi_sheet']] + ([st['prof_sheet']] if prof else [])
        p = (f"Using the character design(s) from the reference sheet(s) exactly (same markings, same droopy left ear"
             + (", same face, glasses and suit" if prof else "") + f"), create a single vertical cinematic film frame: {prompt} {STYLE}")
        r = fal('google/nano-banana-2.1/edit', {'prompt': p, 'image_urls': refs, 'aspect_ratio': '9:16', 'resolution': '2K'})
        st['kf_' + sid] = r['images'][0]['url']; dl(st['kf_' + sid], f'kf_{sid}.png'); log('keyframe', sid); save()
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(one, SHOTS))

def step_clips():
    def one(s):
        sid, _, _, motion = s
        if 'clip_' + sid in st: return
        r = fal('kling/v4/image-to-video', {'start_image_url': st['kf_' + sid], 'prompt': motion + " Keep the hand-inked 2D anime style and character design consistent.",
                                             'duration': 5, 'resolution': '720p'})
        st['clip_' + sid] = r['video']['url']; dl(st['clip_' + sid], f'clip_{sid}.mp4'); log('clip', sid); save()
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(one, SHOTS))

def step_audio():
    if 'vo' not in st:
        text = ' '.join(l for _, l in VO)
        for voice in ('George', 'Brian', 'Rachel'):
            try:
                r = fal('fal-ai/elevenlabs/tts/eleven-v3', {'text': text, 'voice': voice, 'timestamps': True, 'stability': 0.5}); break
            except Exception as e: log('tts voice failed', voice, e)
        st['vo'] = r['audio']['url']; dl(st['vo'], 'vo.mp3'); st['vo_voice'] = voice; save(); log('vo', voice)
    if 'words' not in st:  # word timings from transcription (robust regardless of TTS timestamp format)
        r = fal('fal-ai/elevenlabs/speech-to-text/scribe-v2', {'audio_url': st['vo'], 'diarize': False, 'tag_audio_events': False, 'language_code': 'eng'})
        st['words'] = [w for w in r['words'] if w.get('type', 'word') == 'word']; save(); log('words', len(st['words']))
    if 'music' not in st:
        r = fal('elevenlabs/music/v2.5', {'prompt': "Gentle, melancholic solo piano with soft shakuhachi flute and warm strings, slow tempo, bittersweet and hopeful, cinematic, Japanese feel, no vocals",
                                          'music_length_ms': 50000, 'force_instrumental': True})
        st['music'] = r['audio']['url']; dl(st['music'], 'music.mp3'); save(); log('music')

def ass_time(t): h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60; return f"{h}:{m:02d}:{s:05.2f}"

def step_edit():
    words = st['words']; dur_vo = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', 'vo.mp3']).decode())
    # map narration lines -> word index ranges -> shot start times
    counts = [len(l.replace('…', ' ').split()) for _, l in VO]; idx = 0; starts = []
    for c in counts: starts.append(words[min(idx, len(words) - 1)]['start']); idx += c
    lead = 0.4; starts = [0.0] + [s + lead for s in starts[1:]]; end = dur_vo + 3.2; X = 0.35
    bounds = list(zip(starts, starts[1:] + [end]))
    parts = []
    for k, ((sid, _), (a, b)) in enumerate(zip(VO, bounds)):
        d = b - a + (X if k < len(VO) - 1 else 0); src = f'clip_{sid}.mp4'
        sd = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src]).decode())
        speed = min(1.0, sd / d)  # slow down if the line is longer than the clip
        out = f'part_{sid}.mp4'; parts.append(out)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf', f"setpts=PTS/{speed},scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p",
                        '-t', f'{d:.3f}', '-an', out], check=True)
    # concat with short crossfades
    inputs = sum([['-i', p] for p in parts], []); fc = ''; prev = '[0:v]'
    for i in range(1, len(parts)):  # part i-1 is X longer than its slot, so each fade starts exactly at shot i's narration start
        fc += f"{prev}[{i}:v]xfade=transition=fade:duration={X}:offset={bounds[i][0]:.3f}[v{i}];"; prev = f'[v{i}]'
    # captions: 2–3 words per caption, current word highlighted
    ev = []; i = 0
    while i < len(words):
        grp = words[i:i + 3]; i += 3
        for j, w in enumerate(grp):
            txt = ' '.join(('{\\c&H3CD7FF&}' + x['text'] + '{\\c&HFFFFFF&}') if k == j else x['text'] for k, x in enumerate(grp))
            e = grp[j + 1]['start'] if j + 1 < len(grp) else (words[i]['start'] if i < len(words) else w['end'] + .3)
            ev.append(f"Dialogue: 0,{ass_time(w['start'])},{ass_time(min(e, w['end'] + .6))},Cap,,0,0,0,,{txt}")
    open('captions.ass', 'w').write("""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,DejaVu Sans,46,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,4,2,2,40,40,330,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + '\n'.join(ev) + '\n')
    t0 = dur_vo + 0.5  # end card after the last word
    card = (f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf:text='HACHIKŌ':fontsize=76:fontcolor=white:x=(w-tw)/2:y=h*0.40:alpha='min(1,max(0,(t-{t0})/0.8))':shadowcolor=black@0.7:shadowx=3:shadowy=3,"
            f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf:text='1923 – 1935':fontsize=40:fontcolor=white:x=(w-tw)/2:y=h*0.40+100:alpha='min(1,max(0,(t-{t0}-0.4)/0.8))':shadowcolor=black@0.7:shadowx=2:shadowy=2")
    fc += f"{prev}ass=captions.ass,{card},fade=t=out:st={end-0.8:.2f}:d=0.8[vout];"
    n = len(parts)
    fc += f"[{n}:a]volume=1.0,adelay=0|0[vo];[{n+1}:a]volume=0.22,afade=t=out:st={end-2:.2f}:d=2[mu];[vo][mu]amix=inputs=2:duration=longest:normalize=0[aout]"
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + inputs + ['-i', 'vo.mp3', '-i', 'music.mp3', '-filter_complex', fc, '-map', '[vout]', '-map', '[aout]',
                    '-t', f'{end:.2f}', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-crf', '24', '-preset', 'slow', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', 'hachiko.mp4'], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'hachiko.mp4', '-vf', 'fps=1/2,scale=180:-1,tile=8x3', '-frames:v', '1', 'contact.png'])
    log('edit done', os.path.getsize('hachiko.mp4'))

if __name__ == '__main__':
    steps = sys.argv[1:] or ['refs', 'keyframes', 'clips', 'audio', 'edit']
    for s in steps: log('==', s); globals()['step_' + s]()
