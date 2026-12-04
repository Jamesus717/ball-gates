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
| V | Save the current race as an MP4 (made in the background by `gate_video.py`) |
| Space / R | Restart |
| Esc | Quit |

Pick each column's rule from its dropdown (about 100 in `gate_rules.py`). Each column has its own START BALLS box.

## Files

| File | What |
|---|---|
| `gates.py` | The game (Tkinter) |
| `gate_rules.py` | The rules a column can use |
| `gate_sim.py` | Physics, shared by the game and the video maker so replays match |
| `gate_sounds.py` | Sounds and volume |
| `gate_video.py` | Replays a saved race to MP4 |
| `races/` | Saved races (small JSON: rules, start balls, seed) |
