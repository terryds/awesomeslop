# music.py: the soundtrack (solo piano), one call to ElevenLabs Music on fal. One paid call; receipt kept so it is never paid twice.
import json, os, time, urllib.request
os.chdir(os.path.dirname(os.path.abspath(__file__)))
KEY = open(os.path.expanduser("~/.config/fal/key")).read().strip()
PROMPT = ("Gentle solo piano piece evoking a wistful, nostalgic slice-of-life animated film score, a simple memorable melody "
          "over soft flowing arpeggios, warm felt piano with soft room reverb, a quiet journey on a small rural train through snowy "
          "mountains and changing seasons, tender, unhurried, about 76 bpm, loopable, no vocals, no other instruments")
def req(url, data=None):
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                               headers={"Authorization": "Key " + KEY, "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=120) as f:
        return json.load(f)
if not os.path.exists("music.mp3"):
    if not os.path.exists("music_job.json"):
        json.dump(req("https://queue.fal.run/elevenlabs/music/v2.5", {"prompt": PROMPT, "music_length_ms": 32000, "force_instrumental": True}), open("music_job.json", "w"))
    sub = json.load(open("music_job.json"))
    while req(sub["status_url"]).get("status") != "COMPLETED":
        time.sleep(4)
    urllib.request.urlretrieve(req(sub["response_url"])["audio"]["url"], "music.mp3")
print("music ok", os.path.getsize("music.mp3"))
