# Ball gates

Four to six columns of balls race to the bottom. Balls bounce on the gate below them and knock hits off it; at 0 the gate breaks, the balls fall through and the column's rule changes how many balls there are. First column through all gates wins.

## Run

```
pip install -r requirements.txt
python gates.py
```

Tkinter comes with Python on Windows.

## Keys

| Key | Does |
|---|---|
| P | Next preset (includes "Photo finish") |
| M | Mute |
| V | Save the current race as a 1080x1920 MP4 for Shorts (made in the background by `gate_video.py`) |
| Space / R | Restart |
| Esc | Quit |

The race is a 9:16 frame, scaled to fit your screen. Pick each column's rule (about 100 in `gate_rules.py`) and its START BALLS in the panel on the right.

## Files

| File | What |
|---|---|
| `gates.py` | The game (Tkinter) |
| `gate_rules.py` | The rules a column can use |
| `gate_sim.py` | Physics, shared by the game and the video maker so replays match |
| `gate_draw.py` | Draws each 1080x1920 frame, shared by the game and the video: change the look here |
| `gate_sounds.py` | Sounds and volume |
| `gate_video.py` | Replays a saved race to MP4 |
| `races/` | Saved races (small JSON: rules, start balls, seed) |
