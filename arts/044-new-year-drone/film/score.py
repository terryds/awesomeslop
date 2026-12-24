"""The clock of the film. The score is 120 beats a minute (a beat is 0.5 s, a bar 2 s) and every event of the
picture sits on its grid: music.py plays to these numbers, show.py moves to them."""
BPM = 120.0
BEAT = 60.0 / BPM
DUR = 33.0                 # the loop, seconds (66 beats)
FPS = 30

T_SNAP = 0.42              # the click: the hero's light catches, flickers ...
T_FULL = 0.80              # ... and is fully on; propellers spin up until about 1.5 s
T_PICKUP = 1.5             # the music box's first note
T_VERSE = 2.0              # first line of the tune, music box alone (4 bars, to 10.0)
T_WAVE = 2.8               # the other drones start lighting up, nearest first
T_LIFT = 5.0               # the hero lifts off; a soft pad joins at 6.0
T_SWARM = 8.0              # inside the streams
T_PULL = 12.0              # the camera pulls out: the lift in the music (2 bars, to 16.0)
T_WORDS = (15.5, 16.0, 16.5)   # HAPPY / NEW / YEAR lock, one line per beat; the chorus's downbeat is 16.0
T_MORPH = 19.8             # the same drones leave the words ...
T_YEAR = 22.0              # ... and 2027 is whole, on the chorus's highest note; the big volley opens here
T_FINALE = 26.0            # the last, densest shells (to about 27.6)
T_DIVE = 28.0              # the camera dives back to the one drone
T_LAST = 30.0              # the tune's last note
T_OFF = 32.0               # the light blinks off: one single note; then dark until the loop
