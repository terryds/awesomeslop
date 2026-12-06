#!/usr/bin/env python3
"""stickman-story-short: storyboard.json -> stickman model sheet -> keyframes -> narration + music -> Veo clips -> ffmpeg cut.

A fork of the inked-history-short pipeline (same storyboard format), with a stickman-on-painted-background
look, cheaper models (Nano Banana 2 at 1K, Veo 3.1 Lite) and clips sized to each narration line (4, 6 or 8 s).
Standard library only (Python 3.9+), plus ffmpeg/ffprobe on PATH.

  python3 film.py check   [PROJECT]            tools, fonts and keys (spends nothing)
  python3 film.py plan    PROJECT              storyboard, every planned request and the estimated cost (spends nothing)
  python3 film.py run     PROJECT [STEPS...]   STEPS: refs keyframes audio clips edit (default: all, in order)
  python3 film.py redo    PROJECT kf|clip SHOT re-roll one keyframe (and its clip) or one clip on the next run
  python3 film.py cost    PROJECT              what this project has actually spent (ledger of paid calls)
  python3 film.py animatic PROJECT             free: fake clips from the keyframes (slow zoom), to test the cut

  --dry-run  (with run) prints the requests it would send, with cost, and sends nothing.

Resumable: every finished request is stored in PROJECT/state.json and skipped next time, so a crash or
a re-cut never pays twice. Delete a key from state.json (or use `redo`) to regenerate that one thing.
"""
import concurrent.futures as cf
import difflib, json, os, re, shutil, subprocess, sys, threading, time, unicodedata
import urllib.error, urllib.request, uuid

# ---------------------------------------------------------------- endpoints
FAL_QUEUE = 'https://queue.fal.run/'
EP_IMAGE = 'fal-ai/nano-banana-2'               # model sheets (text to image)
EP_EDIT = 'fal-ai/nano-banana-2/edit'           # keyframes, with the sheets as reference images
EP_VIDEO = 'fal-ai/veo3.1/lite/image-to-video'  # 4, 6 or 8 s per shot, 720p, no audio (the narrator is added in the cut)
EP_TTS = 'fal-ai/elevenlabs/tts/eleven-v3'      # narration through fal (only when there is no ELEVENLABS_API_KEY)
EP_STT = 'fal-ai/elevenlabs/speech-to-text/scribe-v2'
EP_MUSIC = 'elevenlabs/music/v2.5'              # score, always through fal
# Direct ElevenLabs API (used when ELEVENLABS_API_KEY is set): same models, billed to your ElevenLabs credits.
EL_API = 'https://api.elevenlabs.io/v1'
EL_TTS_MODEL = 'eleven_v3'
EL_STT_MODEL = 'scribe_v2'
EL_VOICES = {'George': 'JBFqnCBsd6RMkjVDRZzb', 'Brian': 'nPczCjzI2devNBz1zQrb', 'Alice': 'Xb7hH8MSUJpSbSDYk0k2',
             'Daniel': 'onwK4e9ZLuTAKqWW03F9', 'Lily': 'pFZP5JQG7iQjIQuC4Bku', 'Bill': 'pqHfZKP75CvOlQylNhV4',
             'Sarah': 'EXAVITQu4vr4xnSDxMaL', 'Matilda': 'XrExE9yKIg1WjnnlVkGX'}

# ---------------------------------------------------------------- prices (USD, fal list prices, Dec 2026)
# Nano Banana 2: about $0.08 per 1K image. Veo 3.1 Lite: $0.05 per second of 720p video. These are ESTIMATES.
PRICE = {EP_IMAGE: 0.08, EP_EDIT: 0.08, EP_VIDEO: 0.05, EP_TTS: 0.10, EP_STT: 0.008, EP_MUSIC: 0.60}
PRICE_UNIT = {EP_IMAGE: 'image', EP_EDIT: 'image', EP_VIDEO: 'second', EP_TTS: '1000 characters',
              EP_STT: 'minute', EP_MUSIC: 'minute'}
CLIP_CHOICES = (4, 6, 8)  # what Veo 3.1 Lite offers
SIZES = {'9:16': (720, 1280), '16:9': (1280, 720)}  # the two aspect ratios Veo makes

DEFAULT_STYLE = ("Mixed style: every character is a simple 2D cartoon stickman with clean thick black outlines and flat colours, "
                 "placed inside a richly detailed, semi-realistic digital painting background with cinematic lighting and depth. "
                 "{setting}. No text, no captions, no logos, no watermarks.")
SHEET_STYLE = "Clean 2D cartoon, thick black outlines, flat colours, plain light grey background. No text."
SINGLE = "One single full-bleed image, not a comic page: no panels, borders, insets or split screen."
MOTION_SUFFIX = (" Keep the simple 2D cartoon stickman design exactly consistent (same head, face, thin black line limbs and accessories); "
                 "smooth simple cartoon animation over the painted background. Clothes and accessories stay their normal size and stay on. "
                 "No extra characters appear. No subtitles, no captions, no on-screen text.")

# Fonts: (path, family). The first that exists is used for captions (bold sans) and the end card (serif).
SANS = [('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 'DejaVu Sans'),
        ('/System/Library/Fonts/Supplemental/Arial Bold.ttf', 'Arial'),
        ('/Library/Fonts/Arial Bold.ttf', 'Arial'),
        ('C:/Windows/Fonts/arialbd.ttf', 'Arial'),
        ('/usr/share/fonts/noto/NotoSans-Bold.ttf', 'Noto Sans'),
        ('/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf', 'Noto Sans')]
SERIF = [('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', 'DejaVu Serif'),
         ('/System/Library/Fonts/Supplemental/Georgia Bold.ttf', 'Georgia'),
         ('/Library/Fonts/Georgia Bold.ttf', 'Georgia'),
         ('C:/Windows/Fonts/georgiab.ttf', 'Georgia')]


_LOCK = threading.RLock()  # state.json is written from worker threads


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def die(msg):
    print('ERROR:', msg, file=sys.stderr)
    sys.exit(1)


def read_key(env, *files):
    v = os.environ.get(env, '').strip()
    if v:
        return v
    for f in files:
        p = os.path.expanduser(f)
        if os.path.exists(p):
            return open(p).read().strip()
    return ''


FAL_KEY = read_key('FAL_KEY', '~/.config/fal/api_key', '~/.config/fal/key')
EL_KEY = read_key('ELEVENLABS_API_KEY', '~/.config/elevenlabs/api_key')


# ---------------------------------------------------------------- project
class Project:
    def __init__(self, path):
        self.dir = os.path.abspath(path)
        sb = os.path.join(self.dir, 'storyboard.json')
        if not os.path.exists(sb):
            die(f'no storyboard.json in {self.dir}')
        self.sb = json.load(open(sb, encoding='utf-8'))
        self.state_path = os.path.join(self.dir, 'state.json')
        self.st = json.load(open(self.state_path)) if os.path.exists(self.state_path) else {}
        self.st.setdefault('ledger', [])
        self.validate()

    def save(self):
        with _LOCK:
            tmp = self.state_path + '.tmp'
            json.dump(self.st, open(tmp, 'w'), indent=1, ensure_ascii=False)
            os.replace(tmp, self.state_path)

    def p(self, *parts):
        return os.path.join(self.dir, *parts)

    def validate(self):
        sb = self.sb
        for k in ('title', 'shots'):
            if k not in sb:
                die(f'storyboard.json needs "{k}"')
        sb.setdefault('aspect', '9:16')
        if sb['aspect'] not in SIZES:
            die(f'aspect must be one of {list(SIZES)}')
        sb.setdefault('language', 'en')
        sb.setdefault('characters', [])
        sb.setdefault('voice', 'Brian')
        sb.setdefault('music', 'Light playful storytelling music, pizzicato strings, soft marimba and ukulele, curious and slightly comedic, warm hopeful ending')
        sb.setdefault('subtitle', '')
        ids = {c['id'] for c in sb['characters']}
        for c in sb['characters']:
            for k in ('id', 'description'):
                if k not in c:
                    die(f'character needs "{k}": {c}')
        if not 4 <= len(sb['shots']) <= 10:
            die('use 4 to 10 shots (5-7 is the format)')
        seen = set()
        for s in sb['shots']:
            for k in ('id', 'image', 'motion', 'line'):
                if not s.get(k):
                    die(f'shot needs "{k}": {s.get("id")}')
            if not re.fullmatch(r'[a-z0-9_]+', s['id']) or s['id'] in seen:
                die(f'shot ids must be unique, lowercase: {s["id"]}')
            seen.add(s['id'])
            for c in s.get('characters', []):
                if c not in ids:
                    die(f'shot {s["id"]} uses unknown character "{c}"')

    @property
    def style(self):
        return self.sb.get('style') or DEFAULT_STYLE.format(setting=self.sb.get('setting', 'Simple, readable setting'))

    def narration(self):
        return ' '.join(s['line'].strip() for s in self.sb['shots'])

    def size(self):
        return SIZES[self.sb['aspect']]


# ---------------------------------------------------------------- http
def http_json(url, data=None, headers=None, method=None, timeout=120):
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=body, method=method or ('POST' if data is not None else 'GET'),
                               headers={'Content-Type': 'application/json', **(headers or {})})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as f:
            return json.load(f)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'{e.code} {url.split("?")[0]}: {e.read()[:500].decode(errors="replace")}') from None


def fal(endpoint, args, timeout=1800, P=None, key=None):
    """Queue a fal request and wait for it. With P and key, the queued request is saved in state.json first, so
    if this process dies, the next run picks the same request up again instead of paying for a new one."""
    if not FAL_KEY:
        die('FAL_KEY is not set')
    h = {'Authorization': 'Key ' + FAL_KEY}
    pend = (P.st.setdefault('pending', {}) if P else {})
    if key and key in pend:
        sub = pend[key]
        log('resuming queued request for', key)
    else:
        sub = http_json(FAL_QUEUE + endpoint, args, h)
        sub = {k: sub[k] for k in ('status_url', 'response_url', 'request_id') if k in sub}
        if P and key:
            with _LOCK:
                pend[key] = sub
                P.save()
    t0 = time.time()
    while True:
        time.sleep(4)
        s = http_json(sub['status_url'], headers=h)
        if s.get('status') == 'COMPLETED':
            break
        if s.get('status') in ('FAILED', 'ERROR', 'CANCELLED'):
            if P and key:
                with _LOCK:
                    pend.pop(key, None)
                    P.save()
            raise RuntimeError(f'{endpoint} failed: {json.dumps(s)[:500]}')
        if time.time() - t0 > timeout:
            raise RuntimeError(f'{endpoint} timed out after {timeout}s (request {sub.get("request_id")})')
    try:
        r = http_json(sub['response_url'], headers=h)
    finally:
        if P and key:
            with _LOCK:
                pend.pop(key, None)
                P.save()
    if isinstance(r, dict) and r.get('detail') and not any(k in r for k in ('images', 'video', 'audio', 'words')):
        raise RuntimeError(f'{endpoint} returned an error: {json.dumps(r)[:500]}')
    return r


def el(path, data=None, files=None, raw=False, timeout=300):
    """Direct ElevenLabs API. data -> JSON body; files -> multipart form."""
    url = EL_API + path
    h = {'xi-api-key': EL_KEY}
    if files is not None:
        b = uuid.uuid4().hex
        body = b''
        for k, v in files.items():
            if isinstance(v, tuple):  # (filename, bytes, mime)
                body += (f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{v[0]}"\r\n'
                         f'Content-Type: {v[2]}\r\n\r\n').encode() + v[1] + b'\r\n'
            else:
                body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        body += f'--{b}--\r\n'.encode()
        r = urllib.request.Request(url, data=body, method='POST',
                                   headers={**h, 'Content-Type': f'multipart/form-data; boundary={b}'})
    else:
        r = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                   method='POST' if data is not None else 'GET',
                                   headers={**h, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as f:
            return f.read() if raw else json.load(f)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'ElevenLabs {e.code} {path.split("?")[0]}: {e.read()[:500].decode(errors="replace")}') from None


def dl(url, path):
    tmp = path + '.part'
    urllib.request.urlretrieve(url, tmp)
    os.replace(tmp, path)
    return path


def ffprobe_dur(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', path]).decode().strip())


def charge(P, endpoint, qty, note):
    with _LOCK:
        _charge(P, endpoint, qty, note)


def _charge(P, endpoint, qty, note):
    usd = round(PRICE.get(endpoint, 0) * qty, 4) if endpoint in PRICE else 0.0
    P.st['ledger'].append({'t': time.strftime('%Y-%m-%dT%H:%M:%S'), 'endpoint': endpoint, 'qty': qty,
                           'unit': PRICE_UNIT.get(endpoint, ''), 'usd_est': usd, 'note': note})


# ---------------------------------------------------------------- planning / cost
def use_el():
    return bool(EL_KEY)


def clip_seconds(P, s=None):
    """Seconds of video to buy for each shot: the shortest of 4/6/8 that covers its narration line.
    Uses the real narration timing once the audio step has run, a words-per-second estimate before."""
    shots = P.sb['shots']
    need = [len(x['line'].split()) / 2.6 + 0.6 for x in shots]
    vo = P.p('audio', 'vo.mp3')
    if 'words' in P.st and os.path.exists(vo):
        try:
            timed = align(P, P.st['words'])
            if timed:
                bounds, _ = shot_bounds(P, timed, ffprobe_dur(vo))
                need = [b - a for a, b in bounds]
        except Exception:
            pass
    out = {}
    for x, d in zip(shots, need):
        forced = x.get('seconds')
        out[x['id']] = forced if forced in CLIP_CHOICES else next((c for c in CLIP_CHOICES if d <= c * 1.1), CLIP_CHOICES[-1])
    return out[s['id']] if s else out


def plan(P, show=True):
    sb = P.sb
    shots, chars = sb['shots'], sb['characters']
    text = P.narration()
    est_vo = max(len(text.split()) / 2.6, len(shots) * 3.5)  # ~2.6 words a second for a calm narrator
    music_s = int(min(max(est_vo + 8, 30), 120))
    rows = []
    for c in chars:
        rows.append((EP_IMAGE, 1, f'model sheet: {c["id"]}'))
    for s in shots:
        rows.append((EP_EDIT if s.get('characters') else EP_IMAGE, 1, f'keyframe {s["id"]}'))
    secs = clip_seconds(P)
    for s in shots:
        rows.append((EP_VIDEO, secs[s['id']], f'clip {s["id"]} ({secs[s["id"]]} s, 720p)'))
    if use_el():
        rows.append(('elevenlabs:' + EL_TTS_MODEL, len(text), f'narration, {len(text)} characters of ElevenLabs credits'))
        rows.append(('elevenlabs:' + EL_STT_MODEL, round(est_vo / 60, 2), 'word timings (Scribe), ElevenLabs credits'))
    else:
        rows.append((EP_TTS, len(text) / 1000, f'narration via fal, {len(text)} characters'))
        rows.append((EP_STT, est_vo / 60, 'word timings via fal'))
    rows.append((EP_MUSIC, music_s / 60, f'score, {music_s} s'))
    total = sum(PRICE.get(e, 0) * q for e, q, _ in rows)
    if show:
        w, h = P.size()
        print(f'\n{sb["title"]}' + (f' · {sb["subtitle"]}' if sb.get('subtitle') else ''))
        print(f'{len(shots)} shots, {sb["aspect"]} ({w}x{h}), narration in "{sb["language"]}", voice {sb["voice"]}, '
              f'about {est_vo:.0f} s of narration' + (' + end card' if sb.get('end_card') else ''))
        print('\nStoryboard')
        for i, s in enumerate(shots, 1):
            who = ', '.join(s.get('characters', [])) or 'no recurring character'
            print(f'  {i}. "{s["line"]}"\n     picture: {s["image"]}\n     camera: {s["motion"]}\n     with: {who}')
        print('\nPlanned requests')
        for e, q, note in rows:
            cost = f'${PRICE[e] * q:.2f}' if e in PRICE else 'ElevenLabs credits'
            print(f'  {e:45s} {note:55s} {cost}')
        el_chars = len(text) if use_el() else 0
        print(f'\nEstimated cost: about ${total:.2f} on fal' + (f' + about {el_chars} ElevenLabs characters (+ a few for Scribe)'
                                                             if use_el() else ' (everything through fal)'))
        print('This is an estimate from list prices; a re-rolled keyframe adds $0.08, a re-rolled clip $0.20 to $0.40.')
    return total, rows


# ---------------------------------------------------------------- steps
def step_refs(P, dry):
    todo = [c for c in P.sb['characters'] if 'sheet_' + c['id'] not in P.st]

    def one(c):
        prompt = (f"Character model sheet. {c['description']} "
                  f"{c.get('sheet') or 'Show the same character three times, full body: standing neutral, shocked with arms up, and happy.'} "
                  f"Consistent design in every pose. {SHEET_STYLE}")
        args = {'prompt': prompt, 'aspect_ratio': '16:9', 'resolution': '1K'}
        if dry:
            return print(f'[dry-run] {EP_IMAGE} {json.dumps(args, ensure_ascii=False)[:300]}...')
        r = fal(EP_IMAGE, args, P=P, key='sheet_' + c['id'])
        url = r['images'][0]['url']
        dl(url, P.p('sheets', c['id'] + '.png'))
        with _LOCK:
            P.st['sheet_' + c['id']] = url
        charge(P, EP_IMAGE, 1, 'sheet ' + c['id'])
        P.save()
        log('sheet', c['id'])
    os.makedirs(P.p('sheets'), exist_ok=True)
    with cf.ThreadPoolExecutor(3) as ex:
        list(ex.map(one, todo))


def step_keyframes(P, dry):
    by_id = {c['id']: c for c in P.sb['characters']}
    todo = [s for s in P.sb['shots'] if 'kf_' + s['id'] not in P.st]

    def one(s):
        cs = s.get('characters', [])
        if cs and not dry and any('sheet_' + c not in P.st for c in cs):
            raise RuntimeError(f'shot {s["id"]}: run the refs step first')
        refs = [P.st.get('sheet_' + c, f'<sheet {c}>') for c in cs]
        if cs:
            looks = '; '.join(f"{by_id[c].get('name', c)}: {by_id[c].get('keep', 'same face, markings and clothes')}" for c in cs)
            prompt = (f"Using the character design(s) from the reference sheet(s) exactly ({looks}), "
                      f"create a single {'vertical ' if P.sb['aspect'] == '9:16' else ''}cinematic film frame: {s['image']} {SINGLE} {P.style}")
            ep, args = EP_EDIT, {'prompt': prompt, 'image_urls': refs, 'aspect_ratio': P.sb['aspect'], 'resolution': '1K'}
        else:
            prompt = f"A single cinematic film frame: {s['image']} {SINGLE} {P.style}"
            ep, args = EP_IMAGE, {'prompt': prompt, 'aspect_ratio': P.sb['aspect'], 'resolution': '1K'}
        if dry:
            return print(f'[dry-run] {ep} {json.dumps(args, ensure_ascii=False)[:300]}...')
        r = fal(ep, args, P=P, key='kf_' + s['id'])
        url = r['images'][0]['url']
        dl(url, P.p('keyframes', s['id'] + '.png'))
        with _LOCK:
            P.st['kf_' + s['id']] = url
        charge(P, ep, 1, 'keyframe ' + s['id'])
        P.save()
        log('keyframe', s['id'])
    os.makedirs(P.p('keyframes'), exist_ok=True)
    with cf.ThreadPoolExecutor(4) as ex:
        for f in [ex.submit(one, s) for s in todo]:
            f.result()


def step_clips(P, dry):
    todo = [s for s in P.sb['shots'] if 'clip_' + s['id'] not in P.st]
    secs = clip_seconds(P)
    if 'words' not in P.st and not dry:
        log('note: no narration yet, clip lengths are estimated from the word count (run the audio step first for exact ones)')

    def one(s):
        if not dry and 'kf_' + s['id'] not in P.st:
            raise RuntimeError(f'shot {s["id"]}: run the keyframes step first')
        n = secs[s['id']]
        args = {'image_url': P.st.get('kf_' + s['id'], f'<keyframe {s["id"]}>'), 'prompt': s['motion'] + MOTION_SUFFIX,
                'duration': f'{n}s', 'aspect_ratio': P.sb['aspect'], 'resolution': '720p', 'generate_audio': False}
        if dry:
            return print(f'[dry-run] {EP_VIDEO} {json.dumps(args, ensure_ascii=False)[:300]}...')
        r = fal(EP_VIDEO, args, P=P, key='clip_' + s['id'])
        url = r['video']['url']
        dl(url, P.p('clips', s['id'] + '.mp4'))
        with _LOCK:
            P.st['clip_' + s['id']] = url
        charge(P, EP_VIDEO, n, 'clip ' + s['id'])
        P.save()
        log('clip', s['id'], f'{n}s')
    os.makedirs(P.p('clips'), exist_ok=True)
    errors = []
    with cf.ThreadPoolExecutor(5) as ex:
        for s, f in [(s, ex.submit(one, s)) for s in todo]:
            try:
                f.result()
            except Exception as e:  # keep the clips that worked; report the rest
                errors.append(f'{s["id"]}: {e}')
    if errors:
        raise RuntimeError('some clips failed (rerun to retry only those):\n  ' + '\n  '.join(errors))


def step_audio(P, dry):
    sb, text = P.sb, P.narration()
    lang = sb['language']
    os.makedirs(P.p('audio'), exist_ok=True)
    vo = P.p('audio', 'vo.mp3')
    if 'vo' not in P.st:
        if use_el():
            voice_id = EL_VOICES.get(sb['voice'], sb['voice'])
            body = {'text': text, 'model_id': EL_TTS_MODEL, 'voice_settings': {'stability': 0.5}}
            if dry:
                print(f'[dry-run] ElevenLabs POST /text-to-speech/{voice_id} model {EL_TTS_MODEL}, {len(text)} characters')
            else:
                audio = el(f'/text-to-speech/{voice_id}?output_format=mp3_44100_128', body, raw=True)
                open(vo, 'wb').write(audio)
                P.st['vo'] = 'elevenlabs:' + voice_id
                P.st['ledger'].append({'t': time.strftime('%Y-%m-%dT%H:%M:%S'), 'endpoint': 'elevenlabs:' + EL_TTS_MODEL,
                                       'qty': len(text), 'unit': 'characters', 'usd_est': 0, 'note': 'narration (ElevenLabs credits)'})
                P.save()
                log('narration (ElevenLabs)', sb['voice'])
        else:
            args = {'text': text, 'voice': sb['voice'], 'stability': 0.5}
            if lang and lang != 'en':
                args['language_code'] = lang
            if dry:
                print(f'[dry-run] {EP_TTS} voice {sb["voice"]}, {len(text)} characters')
            else:
                r = fal(EP_TTS, args, P=P, key='vo')
                P.st['vo'] = r['audio']['url']
                dl(P.st['vo'], vo)
                charge(P, EP_TTS, len(text) / 1000, 'narration')
                P.save()
                log('narration (fal)', sb['voice'])
    if 'words' not in P.st:
        if dry:
            print(f'[dry-run] Scribe word timings ({"ElevenLabs " + EL_STT_MODEL if use_el() else EP_STT})')
        else:
            mins = ffprobe_dur(vo) / 60
            if use_el():
                form = {'model_id': EL_STT_MODEL, 'timestamps_granularity': 'word', 'diarize': 'false',
                        'tag_audio_events': 'false', 'file': ('vo.mp3', open(vo, 'rb').read(), 'audio/mpeg')}
                if lang:
                    form['language_code'] = lang
                r = el('/speech-to-text', files=form)
                P.st['ledger'].append({'t': time.strftime('%Y-%m-%dT%H:%M:%S'), 'endpoint': 'elevenlabs:' + EL_STT_MODEL,
                                       'qty': round(mins, 3), 'unit': 'minutes', 'usd_est': 0, 'note': 'word timings (ElevenLabs credits)'})
            else:
                args = {'audio_url': P.st['vo'], 'diarize': False, 'tag_audio_events': False}
                if lang:
                    args['language_code'] = lang
                r = fal(EP_STT, args, P=P, key='words')
                charge(P, EP_STT, mins, 'word timings')
            P.st['words'] = [{'text': w['text'], 'start': w['start'], 'end': w['end']}
                             for w in r['words'] if w.get('type', 'word') == 'word']
            P.save()
            log('word timings', len(P.st['words']))
    if 'music' not in P.st:
        dur = ffprobe_dur(vo) if os.path.exists(vo) else len(text.split()) / 2.6
        ms = int(min(max(dur + 8, 20), 180) * 1000)
        args = {'prompt': sb['music'] + ', instrumental, no vocals', 'music_length_ms': ms, 'force_instrumental': True}
        if dry:
            print(f'[dry-run] {EP_MUSIC} {ms / 1000:.0f} s: {sb["music"][:120]}')
        else:
            r = fal(EP_MUSIC, args, P=P, key='music')
            P.st['music'] = r['audio']['url']
            dl(P.st['music'], P.p('audio', 'music.mp3'))
            charge(P, EP_MUSIC, ms / 60000, 'score')
            P.save()
            log('score', f'{ms / 1000:.0f} s')


# ---------------------------------------------------------------- the cut
def norm(t):
    t = unicodedata.normalize('NFKD', t.lower())
    return ''.join(ch for ch in t if ch.isalnum())


def script_tokens(P):
    """Narration words, tagged with their shot index. The ellipsis is a pause, not a word."""
    toks = []
    for i, s in enumerate(P.sb['shots']):
        for w in s['line'].replace('…', ' ').replace('...', ' ').replace('—', ' ').split():
            if norm(w):
                toks.append((w, i))
    return toks


def align(P, words):
    """Give every script word a time from Scribe's words (difflib alignment, so a misheard name or
    '1924' vs 'nineteen twenty-four' can't shift every later cut). Returns [(display_text, shot, start, end)]."""
    toks = script_tokens(P)
    a = [norm(w) for w, _ in toks]
    b = [norm(w['text']) for w in words]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    t = [None] * len(toks)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            t[blk.a + k] = (words[blk.b + k]['start'], words[blk.b + k]['end'])
    for op, i1, i2, j1, j2 in sm.get_opcodes():  # spread replaced script words over the replaced transcript span
        if op == 'replace' and j2 > j1:
            s0, s1 = words[j1]['start'], words[j2 - 1]['end']
            n = i2 - i1
            for k in range(n):
                t[i1 + k] = (s0 + (s1 - s0) * k / n, s0 + (s1 - s0) * (k + 1) / n)
    known = [k for k, v in enumerate(t) if v]
    if len(known) < len(toks) * 0.5:
        return None  # alignment failed (e.g. a language without spaces): fall back to Scribe's own words
    for k in range(len(t)):  # interpolate anything still missing
        if not t[k]:
            prev = max([j for j in known if j < k], default=None)
            nxt = min([j for j in known if j > k], default=None)
            if prev is None:
                t[k] = (t[nxt][0], t[nxt][0])
            elif nxt is None:
                t[k] = (t[prev][1], t[prev][1] + 0.3)
            else:
                g0, g1 = t[prev][1], t[nxt][0]
                f = (k - prev) / (nxt - prev)
                t[k] = (g0 + (g1 - g0) * f, g0 + (g1 - g0) * f + 0.05)
    return [(w, i, t[k][0], t[k][1]) for k, (w, i) in enumerate(toks)]


def ass_time(t):
    t = max(0.0, t)
    return f'{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}'


def ass_escape(s):
    return s.replace('\\', '\\\\').replace('{', '(').replace('}', ')')


def pick_font(cands):
    for path, fam in cands:
        if os.path.exists(path):
            return path, fam
    return None, None


def shot_bounds(P, timed, dur_vo):
    """Cut points: shot k starts just before its line's first word (in the pause), shot 0 at 0."""
    n = len(P.sb['shots'])
    first = [None] * n
    last_end = [None] * n
    for w, i, a, b in timed:
        if first[i] is None:
            first[i] = a
        last_end[i] = b
    for i in range(n):  # a shot whose words all failed to align: put it between its neighbours
        if first[i] is None:
            first[i] = (first[i - 1] + 0.5) if i else 0.0
            last_end[i] = first[i]
    starts = [0.0]
    for i in range(1, n):
        gap0 = last_end[i - 1] if last_end[i - 1] is not None else first[i]
        cut = max(gap0 + (first[i] - gap0) * 0.5, first[i] - 0.3) if first[i] > gap0 else first[i]
        starts.append(max(cut, starts[-1] + 1.0))
    end = dur_vo + (3.2 if P.sb.get('end_card') else 1.2)  # room for the end card, or a short tail
    return list(zip(starts, starts[1:] + [end])), end


def step_edit(P, dry, out_name=None):
    sb = P.sb
    W, H = P.size()
    vo = P.p('audio', 'vo.mp3')
    music = P.p('audio', 'music.mp3')
    if dry:
        return print(f'[dry-run] ffmpeg cut -> {out_name or sb.get("slug", "short")}.mp4 ({W}x{H}, H.264 yuv420p, AAC)')
    for f in [vo] + [P.p('clips', s['id'] + '.mp4') for s in sb['shots']]:
        if not os.path.exists(f):
            die(f'missing {f}: run the earlier steps first')
    if 'words' not in P.st:
        die('no word timings: run the audio step first')
    words = P.st['words']
    dur_vo = ffprobe_dur(vo)
    timed = align(P, words)
    if timed is None:
        log('alignment fell back to the transcript words')
        timed, k = [], 0
        lines = [len(s['line'].split()) for s in sb['shots']]
        for i, c in enumerate(lines):
            for w in words[k:k + c]:
                timed.append((w['text'], i, w['start'], w['end']))
            k += c
        for w in words[k:]:
            timed.append((w['text'], len(lines) - 1, w['start'], w['end']))
    bounds, end = shot_bounds(P, timed, dur_vo)
    X = 0.35  # crossfade length
    work = P.p('work')
    os.makedirs(work, exist_ok=True)
    parts, slow = [], []
    for k, (s, (a, b)) in enumerate(zip(sb['shots'], bounds)):
        # FIX 2 (from the Hachiko first cut): every part but the last runs X longer than its slot, so the
        # crossfade eats that overlap and each shot still starts exactly on its line.
        d = b - a + (X if k < len(bounds) - 1 else 0)
        src = P.p('clips', s['id'] + '.mp4')
        speed = min(1.0, ffprobe_dur(src) / d)  # slow the clip down if the line is longer than the clip
        if k == len(bounds) - 1:
            speed = max(speed, 0.7)  # the last shot slows at most to 0.7x, then holds its last frame
        elif speed < 0.55:
            slow.append(f'{s["id"]} plays at {speed:.2f}x (line {d:.1f}s, clip {ffprobe_dur(src):.0f}s): shorten that line or set "seconds": 8 on the shot')
        out = os.path.join(work, f'part_{s["id"]}.mp4')
        parts.append(out)
        vf = (f'setpts=PTS/{speed:.5f},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},'
              f'fps=24,format=yuv420p')
        if k == len(bounds) - 1:  # the last clip holds its last frame under the end card
            vf += f',tpad=stop_mode=clone:stop_duration={max(0.0, d):.3f}'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf', vf, '-t', f'{d:.3f}', '-an',
                        '-c:v', 'libx264', '-crf', '16', '-preset', 'veryfast', out], check=True)
    for m in slow:
        log('warning:', m)

    # captions: up to three words at a time, the spoken word in yellow
    fs = round(46 * W / 720) if W <= H else 42
    margin_v = {'9:16': 330, '4:5': 170, '1:1': 110, '16:9': 64}[sb['aspect']]
    sans_path, sans_fam = pick_font(SANS)
    serif_path, _ = pick_font(SERIF)
    serif_path = serif_path or sans_path
    ev, groups = [], []
    for k in range(len(sb['shots'])):  # three words at a time, never across two lines
        line = [x for x in timed if x[1] == k]
        grp = []
        for x in line:  # a caption also ends at a comma or a full stop, so it never straddles two sentences
            grp.append(x)
            if len(grp) == 3 or x[0].rstrip().endswith(('.', ',', ':', ';', '?', '!', '…')):
                groups.append(grp)
                grp = []
        if grp:
            groups.append(grp)
    for g, grp in enumerate(groups):
        nxt = groups[g + 1][0][2] if g + 1 < len(groups) else None
        for j, (w, _, a, b) in enumerate(grp):
            txt = ' '.join(('{\\c&H3CD7FF&}' + ass_escape(x[0]) + '{\\c&HFFFFFF&}') if q == j else ass_escape(x[0])
                           for q, x in enumerate(grp))
            e = grp[j + 1][2] if j + 1 < len(grp) else (nxt if nxt is not None else b + 0.3)
            ev.append(f'Dialogue: 0,{ass_time(a)},{ass_time(min(e, b + 0.6))},Cap,,0,0,0,,{txt}')
    ass = os.path.join(work, 'captions.ass')
    open(ass, 'w', encoding='utf-8').write(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{sans_fam or 'Arial'},{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,4,2,2,40,40,{margin_v},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + '\n'.join(ev) + '\n')

    # end card (text files, so quotes and colons in titles need no escaping)
    open(os.path.join(work, 'title.txt'), 'w', encoding='utf-8').write(sb.get('end_card') or sb['title'])
    open(os.path.join(work, 'subtitle.txt'), 'w', encoding='utf-8').write(sb.get('subtitle', ''))
    t0 = dur_vo + 0.5
    ty = 'h*0.40' if H > W else 'h*0.36'
    tfs, sfs = (76, 40) if H >= W else (64, 34)

    def esc_path(p):
        return p.replace('\\', '/').replace(':', '\\:').replace("'", "\\'")
    card = (f"drawtext=fontfile='{esc_path(serif_path)}':textfile='{esc_path(os.path.join(work, 'title.txt'))}':fontsize={tfs}:"
            f"fontcolor=white:x=(w-tw)/2:y={ty}:alpha='min(1,max(0,(t-{t0:.2f})/0.8))':borderw=3:bordercolor=black@0.55:shadowcolor=black@0.7:shadowx=3:shadowy=3")
    if sb.get('subtitle'):
        card += (f",drawtext=fontfile='{esc_path(serif_path)}':textfile='{esc_path(os.path.join(work, 'subtitle.txt'))}':"
                 f"fontsize={sfs}:fontcolor=white:x=(w-tw)/2:y={ty}+{tfs + 24}:alpha='min(1,max(0,(t-{t0 + 0.4:.2f})/0.8))':"
                 f"borderw=2:bordercolor=black@0.55:shadowcolor=black@0.7:shadowx=2:shadowy=2")
    # darken the picture under the end card so the title reads on any frame
    # (bright snowy last shots made the subtitle unreadable at -0.12, so dim harder and outline the text)
    card = f"eq=brightness='-0.22*min(1,max(0,(t-{t0:.2f})/0.8))':eval=frame," + card
    if not sb.get('end_card'):  # no end card: the film just fades out after the last line
        card = 'null'

    inputs = sum([['-i', p] for p in parts], [])
    fc, prev = '', '[0:v]'
    for k in range(1, len(parts)):
        fc += f'{prev}[{k}:v]xfade=transition=fade:duration={X}:offset={bounds[k][0]:.3f}[v{k}];'
        prev = f'[v{k}]'
    fonts_dir = os.path.dirname(sans_path) if sans_path else None
    ass_opt = f"ass='{esc_path(ass)}'" + (f":fontsdir='{esc_path(fonts_dir)}'" if fonts_dir else '')
    fc += f'{prev}{ass_opt},{card},fade=t=out:st={end - 0.8:.2f}:d=0.8,format=yuv420p[vout];'
    n = len(parts)
    has_music = os.path.exists(music)
    if has_music:
        fc += (f'[{n}:a]aresample=48000[vo];[{n + 1}:a]aresample=48000,volume={sb.get("music_volume", 0.22)},'
               f'afade=t=out:st={end - 2:.2f}:d=2[mu];[vo][mu]amix=inputs=2:duration=longest:normalize=0,'
               f'loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[aout]')
    else:
        fc += f'[{n}:a]aresample=48000,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[aout]'
    slug = out_name or sb.get('slug') or re.sub(r'[^a-z0-9]+', '-', norm(sb['title']) or 'short')
    out = P.p(slug + '.mp4')
    # FIX 1 (from the Hachiko first cut): plain 4:2:0 High profile H.264. 4:4:4 does not play on phones.
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + inputs + ['-i', vo] + (['-i', music] if has_music else []) +
                   ['-filter_complex', fc, '-map', '[vout]', '-map', '[aout]', '-t', f'{end:.2f}',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-level', '4.0', '-crf', '23',
                    '-preset', 'slow', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000', '-movflags', '+faststart', out],
                   check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out, '-vf',
                    f'fps=1/2,scale={180 if H > W else 320}:-1,tile={8 if H > W else 5}x{3 if H > W else 5}',
                    '-frames:v', '1', P.p(slug + '-contact.png')], check=False)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{bounds[0][1] * 0.6:.2f}', '-i', out, '-frames:v', '1',
                    '-q:v', '3', P.p(slug + '-poster.jpg')], check=False)
    json.dump({'bounds': bounds, 'end': end, 'words': [(w, i, round(a, 3), round(b, 3)) for w, i, a, b in timed]},
              open(os.path.join(work, 'cut.json'), 'w'), indent=1, ensure_ascii=False)
    log(f'done: {out} ({os.path.getsize(out) / 1e6:.1f} MB, {end:.1f} s)')
    return out


def step_animatic(P):
    """Free stand-in clips: each keyframe with a slow push-in. Lets you test the cut without paying for video."""
    W, H = P.size()
    os.makedirs(P.p('clips'), exist_ok=True)
    for s in P.sb['shots']:
        src = next((P.p('keyframes', s['id'] + e) for e in ('.png', '.jpg', '.webp') if os.path.exists(P.p('keyframes', s['id'] + e))), None)
        if not src:
            die(f'no keyframe for {s["id"]}')
        out = P.p('clips', s['id'] + '.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', src, '-vf',
                        f'scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},'
                        f"zoompan=z='1+0.0008*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={24 * clip_seconds(P, s)}:s={W}x{H}:fps=24,format=yuv420p",
                        '-frames:v', str(24 * clip_seconds(P, s)), out], check=True)
        log('animatic clip', s['id'])


# ---------------------------------------------------------------- check
def check(P=None):
    ok = True
    print(f'python {sys.version.split()[0]}', 'ok' if sys.version_info >= (3, 9) else 'TOO OLD (need 3.9+)')
    ok &= sys.version_info >= (3, 9)
    for tool in ('ffmpeg', 'ffprobe'):
        if not shutil.which(tool):
            print(f'{tool}: MISSING  (Mac: brew install ffmpeg · Ubuntu: sudo apt install ffmpeg · Windows: winget install ffmpeg)')
            ok = False
    if shutil.which('ffmpeg'):
        filters = subprocess.run(['ffmpeg', '-hide_banner', '-filters'], capture_output=True, text=True).stdout
        enc = subprocess.run(['ffmpeg', '-hide_banner', '-encoders'], capture_output=True, text=True).stdout
        need = {'ass (libass, captions)': ' ass ' in filters, 'drawtext (freetype, end card)': ' drawtext ' in filters,
                'xfade': ' xfade ' in filters, 'libx264': 'libx264' in enc, 'loudnorm': ' loudnorm ' in filters}
        for k, v in need.items():
            print(f'ffmpeg {k}:', 'ok' if v else 'MISSING')
        if not all(need.values()):
            ok = False
            print('  -> this ffmpeg build lacks something. Mac: brew install ffmpeg-full (or brew reinstall ffmpeg); '
                  'Ubuntu/Debian: sudo apt install ffmpeg')
    sp, sf = pick_font(SANS)
    print('caption font:', f'{sf} ({sp})' if sp else 'none of the usual bold fonts found; libass will pick a fallback')
    print('FAL_KEY:', 'set' if FAL_KEY else 'MISSING  -> create one at https://fal.ai/dashboard/keys (add credit at https://fal.ai/dashboard/billing), then: export FAL_KEY=...')
    ok &= bool(FAL_KEY)
    if EL_KEY:
        try:
            sub = el('/user/subscription')
            left = sub['character_limit'] - sub['character_count']
            print(f'ELEVENLABS_API_KEY: set, {left} characters left this period')
        except Exception as e:
            print('ELEVENLABS_API_KEY: set, but the balance check failed (the key may lack the user_read permission):', str(e)[:160])
    else:
        print('ELEVENLABS_API_KEY: not set  -> narration and word timings go through fal instead (works, billed by fal). '
              'To use your own ElevenLabs credits: https://elevenlabs.io/app/settings/api-keys, then: export ELEVENLABS_API_KEY=...')
    if P:
        plan(P, show=False)
        print('storyboard.json: ok')
    print('READY' if ok else 'NOT READY')
    return ok


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    dry = '--dry-run' in sys.argv
    if not a or a[0] in ('-h', 'help'):
        print(__doc__)
        return
    cmd = a[0]
    if cmd == 'check':
        sys.exit(0 if check(Project(a[1]) if len(a) > 1 else None) else 1)
    if len(a) < 2:
        die('give the project folder (the one with storyboard.json)')
    P = Project(a[1])
    if cmd == 'plan':
        plan(P)
    elif cmd == 'cost':
        fal_usd = sum(x['usd_est'] for x in P.st['ledger'])
        for x in P.st['ledger']:
            print(f"{x['t']}  {x['endpoint']:45s} {x['qty']:>8} {x['unit']:16s} ${x['usd_est']:.3f}  {x['note']}")
        el_chars = sum(x['qty'] for x in P.st['ledger'] if x['endpoint'] == 'elevenlabs:' + EL_TTS_MODEL)
        print(f'fal: ${fal_usd:.2f} (list prices)' + (f' · ElevenLabs: {el_chars} characters for the narration' if el_chars else ''))
    elif cmd == 'redo':
        kind, sid = a[2], a[3]
        keys = ['kf_' + sid, 'clip_' + sid] if kind == 'kf' else ['clip_' + sid] if kind == 'clip' else die('redo kf|clip SHOT')
        for k in keys:
            P.st.pop(k, None)
        P.save()
        print('will regenerate', keys)
    elif cmd == 'animatic':
        step_animatic(P)
    elif cmd == 'run':
        steps = a[2:] or ['refs', 'keyframes', 'audio', 'clips', 'edit']
        if dry:
            plan(P)
            print()
        for s in steps:
            if s not in ('refs', 'keyframes', 'clips', 'audio', 'edit'):
                die(f'unknown step {s}')
            log('==', s + (' (dry run)' if dry else ''))
            globals()['step_' + s](P, dry)
        if not dry:
            print(f'spent so far (list prices): ${sum(x["usd_est"] for x in P.st["ledger"]):.2f} on fal')
    else:
        die(f'unknown command {cmd}')


if __name__ == '__main__':
    main()
