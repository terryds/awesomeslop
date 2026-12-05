#!/usr/bin/env python3
"""Finish ep.1: fix keyframes, generate remaining clips, transcribe, edit with subtitles + end card."""
import base64, json, os, subprocess, sys, concurrent.futures as cf
sys.path.insert(0, '/home/exedev/foodrama'); sys.path.insert(0, '/home/exedev/hachiko')
import drama as D, pipeline as P
os.chdir('/home/exedev/foodrama')
ADULT = (" IMPORTANT: Bu Bawang is a grown adult woman and mother with tall, slim ADULT body proportions (long legs, adult torso), the same height as the other adults, not a child.")
D.KF['k3'] = (D.KF['k3'][0], D.KF['k3'][1] + ADULT)
D.KF['k4b'] = (D.KF['k4b'][0], D.KF['k4b'][1] + ADULT + " The office walls are plain glass and marble with NO text, NO logo, NO signage anywhere.")
D.KF['k5'] = (D.KF['k5'][0], D.KF['k5'][1].replace("a CEO in an emerald green blazer", "wearing her emerald green CEO blazer with gold buttons and black trousers (NOT a dress)") + ADULT)
def fix_images():
    if D.st.get('fixed'): return
    for k in ('k3', 'k4b', 'k5'): D.st.pop('kf_' + k, None)
    D.step_keyframes(); D.st['fixed'] = True; D.save()
LINES = {  # subtitle lines per clip, in spoken order
 'c1': ["Bu, bentar lagi beres nih!"],
 'c2': ["Gimana kita hidup tanpa Bapak, Nak...", "Eh, bentar. Kok enak banget?!"],
 'c3': ["Kentang goreng! Anget-anget!", "Enak pol, Bu!"],
 'c4': ["Bos! Ribuan order masuk, stok habis total!"],
 'c5': ["Nak, anak kami sudah berminggu-minggu nggak bisa ditelepon.", "Besok pagi... stok aman."],
}
def transcribe(cid):
    if 'tr_' + cid in D.st: return
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'clip_{cid}.mp4', '-vn', '-ac', '1', '-ar', '16000', '-b:a', '48k', f'a_{cid}.mp3'], check=True)
    b = base64.b64encode(open(f'a_{cid}.mp3', 'rb').read()).decode()
    r = P.fal('fal-ai/elevenlabs/speech-to-text/scribe-v2', {'audio_url': 'data:audio/mpeg;base64,' + b, 'diarize': False, 'tag_audio_events': False, 'language_code': 'ind'})
    D.st['tr_' + cid] = {'text': r['text'], 'words': [w for w in r['words'] if w.get('type', 'word') == 'word']}; D.save(); P.log('heard', cid, '|', r['text'])
def segments(cid, dur):
    """Split the heard words into len(LINES) groups at the biggest pauses -> [(start, end, text)]."""
    w = D.st['tr_' + cid]['words']; lines = LINES.get(cid, [])
    if not lines: return []
    if not w: return [(0.5 + i * dur / len(lines), (i + 1) * dur / len(lines), t) for i, t in enumerate(lines)]
    gaps = sorted(range(1, len(w)), key=lambda i: w[i]['start'] - w[i - 1]['end'], reverse=True)[:len(lines) - 1]
    cuts = [0] + sorted(gaps) + [len(w)]
    return [(max(0, w[a]['start'] - 0.15), min(dur, w[b - 1]['end'] + 0.5), t) for a, b, t in zip(cuts, cuts[1:], lines)]
def T(t): return f"{int(t//3600)}:{int(t%3600//60):02d}:{t%60:05.2f}"
ORDER = ['c1', 'c2', 'c3', 'tower', 'c4', 'c5', 'end']
def edit():
    V = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p"
    A = ['-c:a', 'aac', '-ar', '44100', '-ac', '2', '-b:a', '128k']
    X = ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-preset', 'medium']
    parts = []; ev = []; t = 0.0
    def dur(f): return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f]).decode())
    for item in ORDER:
        out = f'p_{item}.mp4'
        if item == 'tower':
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', 'kf_k4a.png', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-t', '2.2',
                            '-vf', "scale=1080:1920,zoompan=z='1+0.10*on/53':x='iw/2-(iw/zoom/2)':y='ih*0.25-(ih/zoom*0.25)':d=53:s=720x1280:fps=24,format=yuv420p"] + X + A + ['-shortest', out], check=True)
        elif item == 'end':
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-sseof', '-0.1', '-i', parts[-1], '-frames:v', '1', 'last.png'], check=True)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', 'last.png', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-t', '2.6',
                            '-vf', "gblur=sigma=14,eq=brightness=-0.35:saturation=0.6,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='BERSAMBUNG...':fontsize=64:fontcolor=white:"
                                   "x=(w-tw)/2:y=(h-th)/2:alpha='min(1,t/0.5)':shadowcolor=black:shadowx=3:shadowy=3,fps=24,format=yuv420p"] + X + A + ['-shortest', out], check=True)
        else:
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'clip_{item}.mp4', '-vf', V] + X + A + [out], check=True)
            d = dur(out)
            for a, b, text in segments(item, d):
                ev.append(f"Dialogue: 0,{T(t+a)},{T(t+b)},Sub,,0,0,0,,{text}")
        parts.append(out); t += dur(out)
    open('subs.ass', 'w').write("""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,DejaVu Sans,44,&H0000E6FF,&H0000E6FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,4,2,2,50,50,300,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + '\n'.join(ev) + '\n')
    open('list.txt', 'w').write(''.join(f"file '{p}'\n" for p in parts))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'list.txt', '-c', 'copy', 'joined.mp4'], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'joined.mp4', '-vf', 'ass=subs.ass', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-crf', '24', '-preset', 'slow',
                    '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', 'episode1.mp4'], check=True)
    P.log('edit done', os.path.getsize('episode1.mp4'), f'{t:.1f}s')
if __name__ == '__main__':
    fix_images()
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(D.clip, ['c1', 'c3', 'c4', 'c5']))
    for c in LINES: transcribe(c)
    edit()
    rep = '\n'.join(f"- {c}: wanted \"{' / '.join(LINES[c])}\" → heard \"{D.st['tr_'+c]['text']}\"" for c in LINES)
    open('report.txt', 'w').write(rep)
