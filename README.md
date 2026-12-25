# Ball gates

## Boss battles (by hand for now, not automated: Borty 2026-12-24)
`boss.py` makes play-along boss fights on a 3D road. Two exercises per boss (`winks`, `thumb`, `clench`, `toes`), each
shown for one bar with a 3 2 1. About 35 seconds, four short rounds: taps, charge-ups, "stay still" attacks, then one side holds while the other taps, then a finisher.
Bosses, all our own designs: Kettlor, Mothlock, Gongzo, Marlina, Nimbra, Brushido, Kitsura, DJ Hexa. Each has its own tune (`TUNES` in
`rhythm_sound.py`), speeds and beat patterns. To add one: a draw function and an arena in `boss_art.py`, a tune, an entry in `BOSSES`.

    python boss.py --boss gongzo --out samples

## Rhythm games (what gets posted since 2026-12-24)
`rhythm.py` makes play-along videos: a cartoon character shows the move while coloured notes fall to a beat, over
four levels: `wink` (eyebrows join at level 3, speed stays the same), `fingers` (thumb to each finger), `feet` (monster in
bed curls its toes), `clench` (gym bear, every squeeze claps). Long notes are held; from level 3 one column holds while the
others tap (not in `fingers`: one thumb). All characters are our own designs: never draw ones from shows or games. Keep them
clothed and goofy; `feet` and `clench` stay monsters and animals.

    python rhythm.py --game wink --out samples      # one video
    python rhythm.py --daily 2                      # two different games into queue/

`rhythm_art.py` has the pen and all the characters, `rhythm_sound.py` writes the music. To add a game: one draw function and one
entry in `GAMES`. The ball formats below still work by hand but are no longer in the daily run.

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

The race is a 9:16 frame, scaled to fit your screen. Pick each column's rule (about 160 in `gate_rules.py`) and its START BALLS in the panel on the right.

## Automation (no clicking, no AI)

```
python batch.py --count 3        # find 3 exciting races, render them into queue/ with titles
python upload.py --dry-run       # check what would go up
python upload.py                 # upload queue/ to YouTube as private, move to uploaded/
```

`run_daily.bat` does both. Point Windows Task Scheduler at it to run every day. `uploaded/uploads.csv` lists every video with its link.

`batch.py` gives each video a race scheme and its own gates (see below), tries 12 rule sets per video (up to 36 if none fits the scheme) and keeps the most exciting match, 15 to 50 seconds long. Titles come from templates in `batch.py`. `--out FOLDER` renders somewhere other than `queue/` (use it for tests: everything in `queue/` gets posted), `--scheme comeback|steady|photo` forces one kind of race.

### Race variety
| Scheme | What happens |
|---|---|
| `comeback` | Whoever leads halfway through the winner's race does not win |
| `steady` | One column is never behind, from 2 s after the drop to the finish |
| `photo` | 1st and 2nd are 0.03 to 0.15 s apart |

- 3 videos get one of each. If no match turns up the best other race is used (and saved with the scheme it really is, or `open`).
- **Gates:** 2 to 4 gates per race are special, the same in all columns: **tough** (1.7x the hits), **weak** (half), **bouncy** (slower), **rapid** (faster), **narrow** (only the middle of the column counts). Settings in `GATE_TYPES` in `gate_sim.py`.
- **Rules** are grouped into look-alike families in `gate_rules.py`; the 4 columns always come from 4 different families.
- **Fresh every day:** `posted/variety_history.json` remembers a week of races. No gate layout and no scheme + families mix repeats within 7 days, rules used in the last 2 days sit out, and one day's videos differ in special gates and share at most 2 families. Runs with `--out` keep their own history in that folder.
- The race JSON saves seed, rules, starts, gates and scheme, so `gate_video.py` re-renders it exactly. Older JSON without gates plays with normal gates.

### YouTube setup (once)

1. Make the test channel on YouTube.
2. Go to console.cloud.google.com and make a new project.
3. **APIs & Services → Library:** enable **YouTube Data API v3**.
4. **OAuth consent screen:** External, add your Google account as a test user, then **Publish app** (set it to "In production"). Otherwise Google signs you out every 7 days and the daily run stops. Google shows an "unverified app" warning when you sign in; that's fine for your own app.
5. **Credentials → Create credentials → OAuth client ID → Desktop app.** Download the JSON and save it here as `client_secret.json`.
6. `pip install -r requirements.txt`, then run `python upload.py` once by hand. A browser opens: pick the test channel. The sign-in is saved to `token.json`.

**Videos stay private** until Google audits the API project (free, but slow: the "YouTube API Services - Audit and Quota Extension Form"). Private is fine for testing.

## Posting through Buffer (TikTok, Instagram, YouTube)
- `buffer_post.py` uploads each video in `queue/` to Buffer once, then makes a post on every connected TikTok, Instagram (Reel) and YouTube (Short) channel.
- **Drafts by default**: approve them in Buffer. `--queue` schedules each video at the next free slot (12:00, 17:00, 20:00 local; change with `--slots`), the same time on every channel. `--dry-run` to check first.
- Needs `BUFFER_API_KEY=...` in `.env` (gitignored). The key needs the `assets:write` and `assets:read` scopes.
- Buffer free plan: 3 channels, 10 scheduled posts per channel at a time (drafts don't count).
- Done videos move to `posted/`, logged in `posted/posts.csv` (also how it knows which slots are taken). `run_daily.bat` (Windows, Task Scheduler 09:00) still runs the old classic + duel mix. On the Linux server `run_daily.sh` runs `batch.py --daily 3` then `buffer_post.py --queue --slots 12:00,17:00,20:00`.
- **YouTube cap:** YouTube only takes about 3 uploads a day, so once a day (local date of the post's slot) already has 3 YouTube posts in `posts.csv`, later videos that day skip YouTube (logged as `youtube: SKIPPED ...`) and still go to TikTok and Instagram. Change it with `--yt-per-day N` (0 = no cap). Tests: `python -m pytest`.

## Views per format (`stats.py`)
- `python stats.py` reads every post in `posted/posts.csv`, asks Buffer for its numbers (views, likes, comments, shares, reach, watch time) and prints one table per service with a row per format: videos, median views at about 48 h and 7 days, median and mean views now, likes per 1k views, best video.
- **Read only:** it only sends GraphQL queries, never a mutation. Same `BUFFER_API_KEY` as `buffer_post.py`, no new key.
- Every run saves `posted/stats/<date>.csv` (one row per post). Buffer only gives today's totals, so the "48h" (36-72 h after posting) and "7d" (6-9 days) columns come from whichever saved reading is nearest that age. **Run it daily** and they fill in.
- `--json` for other scripts, `--no-save` to skip the snapshot, `--offline` to re-read the snapshots without calling Buffer.
- Format = `race.format` in the video's `.meta.json` in `posted/`, else the file name (`short_` = classic, `duel_`, `trio_`, `flood_`, `rings_`...).
- Posts under 24 h old stay out of the "now" columns. TikTok readings from Buffer are all 0 so far: Buffer doesn't seem to get TikTok's numbers.
- **Schedule it** (not in `run_daily.sh` yet): once a day is enough, Buffer refreshes the numbers about daily. `crontab -e` and add
  `30 8 * * * cd /home/james/ball-gates && ./.venv/bin/python stats.py >> stats.log 2>&1`
  or add `"$PY" stats.py` as the last line inside the `{ ... }` block of `run_daily.sh`.

## Files

| File | What |
|---|---|
| `gates.py` | The game (Tkinter) |
| `gate_rules.py` | The rules a column can use |
| `gate_sim.py` | Physics, shared by the game and the video maker so replays match |
| `gate_draw.py` | Draws each 1080x1920 frame, shared by the game and the video: change the look here |
| `gate_sounds.py` | Sounds and volume |
| `gate_video.py` | Replays a saved race to MP4 |
| `stats.py` | Views per format from Buffer's numbers, snapshots in `posted/stats/` |
| `gate_duels.py` | 1v1 maths races: matchups and the gate tuning that makes them close |
| `gate_voice.py` | Spoken 1v1 title card (edge-tts if installed, else the Windows voices, else silent) |
| `races/` | Saved races (small JSON: rules, start balls, seed) |
| `batch.py` | Finds exciting races, renders them, writes titles into `queue/` |
| `themes.json` | Which colour themes the daily videos use, and when (trials) |
| `upload.py` | Uploads `queue/` to YouTube, moves done videos to `uploaded/` |
| `run_daily.bat` | batch + upload, for Task Scheduler |

## The video
- Opens with the hook: big **1 2 3 4** badges, "PICK 1, 2, 3 OR 4!" and a **3-2-1 countdown** (3 s, `INTRO` in `gate_video.py`), then the balls drop.
- Every column starts with about the same number of balls (40-600, front-runners within 10%). 2 or 3 front-runners are tuned to finish close; the rest are slower.
- **Motion**: balls are smooth shaded sprites that stretch as they fall and squash when they land, with a short trail. The gate under fire gives a little with each hit and cracks at half and a fifth of its hits left (with a snap sound).
- **Gate breaks**: the gate shatters into tumbling pieces plus sparks and a shockwave; deeper gates shake the picture a little more. The last gate of a column punches in, the winner punches in harder. Settings at the top of `gate_draw.py` (`SHAKE_*`, `PUNCH_*`).
- **Sound**: bounce ticks rise in pitch with every gate down; gate breaks have a low thump that gets heavier on deeper gates.
- **Slow-mo** finishes run at half speed with a real in-between frame for every physics step (no doubled frames), so they stay a smooth 60 fps.
- **Finish**: once everyone has a place the other columns fade back and a "#3 WINS! Did you pick it?" card pops up.

## Theme A/B tests
- `gate_draw.THEMES` has five looks: `dark` (the original), `light` (bright background, darker, stronger lane colours), and three trial looks: `sunset` (dusk purple into ember orange, plum cards), `neon` (neon tubes on deep navy) and `candy` (pastel pink-to-sky background, white cards).
- **`themes.json`** says which looks run when. Normally (`"default"`) each video gets whichever theme last week's videos used less (coin flip on a tie), so dark/light stays 50/50 over days.
- A `"trials"` entry runs its themes in a fixed rotation between two dates instead. The current one runs sunset / neon / candy from 2026-12-09 to 2026-12-15: each day starts one theme further on and the day's videos (3 classic, then the duel) step through the list, so every slot and both formats see each theme about equally (28 posts: 10 / 9 / 9; every classic slot and the duel get each theme 2 or 3 times). After the last date it goes back to the default with no code change. To run another trial, add an entry; to stop one early, delete it.
- A missing or broken `themes.json`, or an unknown theme name in it, falls back to dark/light and never stops the daily run. `--theme NAME` forces one look.
- The theme is saved in the race JSON (re-renders match), in `.meta.json` under `"race"`, in the variety history and in **`posted/themes.csv`** (one line per video: made, video file, format, theme, scheme, title). The video file name matches `posted/posts.csv`, so views can be compared per theme.

## Formats (formats/) and the daily run
- Each kind of video is one file in `formats/` that sets `FORMAT = Format(name, prefix, slot, make)`. `batch.py --daily 3` picks 3 DIFFERENT formats at random from there (not yesterday's where possible; the picks are kept in `posted/daily_formats.json`) and makes one of each. Now: `duel`, `trio`, `rings`, `floatrings`, `focus`, `flood`, `mystery`, `sorting`, `galton`, `ramps`, `chaos`, `pendwave`, `jumps`, `harmono`, `ants`, `frost`, `shark`, `sandpile`, `collatz`, `primes`, `butterfly`, `forks`, `fireflies`. Classic is still `batch.py --count N`.
- To add a format: copy `formats/rings.py`, write its simulation (a `to_dict()`/`from_dict()` JSON that `gate_video.render` can draw, like `gate_rings.py`), set a new `prefix` and `slot`, add it to `SIMS` in `gate_video.py` (format -> module, sim class, show class), and it is found automatically. Every non-classic format goes to YouTube first in `buffer_post.py` (3 a day cap, classic max 1).
- Linux: `gate_draw.font()` uses the Noto variable fonts (`/usr/share/fonts/google-noto-vf/`) when the Segoe UI files are missing.
- `--format trio`: 1v1v1 maths race (`gate_trio.py`), three lanes, three rules, e.g. "Factorial Ball vs 2 Tripling Balls vs 30 Fibonacci Balls". Same spoken title card, tuned so all three finish within about 1.5 s with lead changes.
- `--format rings`: "Escape the rings" (`gate_rings.py`). One ball falls inside rotating rings, each with a gap. Slipping through a gap breaks the ring and every ball multiplies; the counter climbs and the video ends on a FINAL COUNT card. 16 to 34 s, deterministic from the seed saved in the JSON.
- `--format floatrings`: the rings with zero or low gravity (0, 6 or 12%). The balls ricochet round until one slips out; when the last ring breaks, gravity switches back on and the crowd rains down.
- `--format focus`: "Ellipse vs stadium" (`gate_focus.py`). About 200 balls burst from one focus of an ellipse at the same speed and all meet again at the other focus, 4 to 5 times. Then the same burst in a stadium never regroups. End card: meetings in each shape.
- `--format flood`: "Will the water reach the bottom?" (`gate_flood.py`). Water fills a grid of open cells (about 59% open, near the tipping point) from the top. Seeds are picked for a late breakthrough or a near miss, about half each. YES / NO end card.
- `--format mystery`: "Mystery drawing" (`gate_mystery.py`). A chain of spinning circles (a Fourier series) draws one of 37 of our own outlines (`gate_shapes.py`), first with 4 circles, then 12, then 90; the end card names it. The title never does. Shapes used in the last 7 days are skipped.
- `--format sorting`: "Sorting race" (`gate_sorting.py`). 4 of 9 sorting algorithms sort the same 44 balls at the same operations per second; the start is random, nearly sorted or only 5 sizes (not the same as last time). Only races with a clear winner between 10.5 s and the 23 s end are used.
- `--format pendwave`: "Pendulum wave" (`gate_pendwave.py`). 14 to 22 balls; ball i swings (n0 + i) times per 24 to 32 s cycle, so they snake, scatter, form 4, 3 and 2 lines, and are back in one line at the end (a countdown shows when). Rows (seen from above) or spokes round a centre. Each ball ticks as it passes the middle.
- `--format jumps`: "Random jumps" (`gate_jumps.py`), the chaos game. A ball hops part of the way to a random corner, 26 slow hops, then up to 3000 a frame until 70k to 100k dots show a fractal (triangle, carpet, box, pentaflake, hexaflake). The end card names it, the title never does; shapes used by this format in the last week are skipped.
- `--format harmono`: "Harmonograph" (`gate_harmono.py`). Two fading pendulums (ratio 1:1, 2:3, 3:4, 1:2..., sometimes a rotary swing) steer one pen ball for 22 to 30 s; the loop counter climbs and the end card gives the total.
- `--format ants`: "2 rules" (`gate_ants.py`), Langton's ant. A ball turns right on blank cells and left on coloured ones, flipping each; after thousands of messy steps it builds a diagonal road and breaks through the wall. A few seeded coloured cells change when and where; the video speeds up, then slows to a steady pace once the road starts. Escapes in 5.5k to 17k steps, 24 to 30 s.
- `--format frost`: "Frost race" (`gate_frost.py`), diffusion-limited growth. Wandering balls stick to a crystal that grows branching arms; which of 4 numbered walls does it touch first? Seeds are kept with a near miss (runner-up 5 cells or fewer away) and a lead change. 24 to 30 s.
- `--format shark`: "Shark vs swarm" (`gate_shark.py`), boids. 90 to 140 balls flock and flee one shark ball that speeds up with every catch; how many survive 30 s? Half the time 1 to 14 survive, half the time a clean sweep after 22 s or more.
- `--format sandpile`: "Sand pile" (`gate_sandpile.py`), the abelian sandpile. Sand pours on 1 to 3 spots in batches that grow 7% each; a cell with 4 grains spills one to each side. How many grains until the pile touches the edge? 6k to 30k grains, 22 to 28 s.
- `--format collatz`: "Collatz coral" (`gate_collatz.py`). The coral of 1..M grows (even turns one way, odd the other), then 4 numbered balls hop down it to 1, one step each at the same pace. Which takes the most steps? The longest is never the biggest number and beats the next by 1 to 5 steps.
- `--format primes`: "Prime spiral" (`gate_primes.py`), Ulam's spiral. A ball walks a square spiral from start 1, 41, 17, 11 or 5; only primes keep their ball. Guess the prime count; the longest diagonal of primes lights up at the end (start 41: 40 in a row). Starts used in the last week are skipped.
- `--format butterfly`: "Butterfly chaos" (`gate_butterfly.py`), the Lorenz attractor. 200 to 300 balls start as one dot and fly round two wings, then chaos tears the dot apart. Which wing holds more when time is up? The lead changes at least twice and the winner is 2 to 20% ahead. 20 to 28 s.
- `--format forks`: "The road forks" (`gate_forks.py`), the bifurcation diagram. 1 path splits into 2, 4, 8, 16, then chaos, then suddenly 3. Every landing plays a note by its height. Two formulas, each also upside down; looks used in the last week are skipped. 25 to 31 s.
- `--format fireflies`: "Fireflies" (`gate_fireflies.py`), coupled clocks. 100 to 170 balls blink at random and only copy their neighbours; guess the second they all blink together (12 to 22 s). Colour = how far a ball is from the crowd's beat. Four layouts; ones used in the last week are skipped.

## 1v1 maths races
```
python batch.py --count 2 --format duel --out C:\temp\duels
```
- Two wide columns: one ball with a fast rule against a round-number crowd with a slow one, e.g. **"Factorial Ball vs 20 Fibonacci Balls"**, **"Doubling Ball vs 5 +1 Balls"**. Matchups are in `gate_duels.MATCHUPS`; the rules (`DUEL_RULES` in `gate_rules.py`) are kept out of the normal 4-column races.
- Each gate break shows the maths ("x5 = 120"). The gate hits are made per race so it lasts about 28 s and the two finish within 0.6 s, mostly with the lone ball coming from behind.
- Opens with a title card ("FACTORIAL BALL / VS / 20 FIBONACCI BALLS / WHO WINS?") read out loud. Voice: `edge-tts` if installed (`pip install edge-tts`; online, free, no key), else the voices built into Windows (offline), else no voice. `BALLGATES_TTS=edge|sapi|off` forces one.
- A matchup isn't reused within a week (when there's another one left).
