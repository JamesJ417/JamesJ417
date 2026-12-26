# Would You Eat Here? launch film

A 27.6-second film about [wouldyoueathere.com](https://wouldyoueathere.com), made entirely from code:
1920 × 1080, 60 fps, H.264 with stereo AAC.

## Rebuild

Needs Node with Playwright and Chromium, Python 3.10+ with `numpy scipy opencv-python-headless`, and FFmpeg.
The three composited cuts use `fx.py` from the Cinetic Studio skill in `.claude/skills/cinetic-studio`.

```sh
cd film
for i in 0 1 2 3; do node render.js frames $i 4 work & done; wait   # every frame as PNG
python3 score.py work/audio                                          # music, effects and mix
python3 compose.py work work/picture.mp4                             # join the tracks, encode
ffmpeg -i work/picture.mp4 -i work/audio/mix.wav -c:v copy -af volume=-1.6dB \
  -c:a aac -b:a 256k -movflags +faststart -shortest out/wouldyoueathere-launch.mp4
node render.js still 2.5 7.5 12.5 out/stills                         # quick stills at chosen seconds
```

`work/` and `out/` are not committed.

## Files

- `film.html` holds every scene, the words and the timing. `window.seek(t)` draws any moment.
- `render.js` captures frames. Inside a composited cut it renders the outgoing scene, the incoming scene and the headline separately.
- `compose.py` joins those with the Cinetic compositor (moving bands at 3.6 s, an opening seam at 9.0 s, a resolution cut at 17.4 s).
- `score.py` synthesises the soundtrack. Effect times are tied to the picture.
- `assets/` holds the site's logo, county map and shoreline art, and the Public Sans typeface.

## What is real and what is staged

- Real, read from the site on 26 December 2026: the name, logo, colours, meter design and its five verdicts with their score bands,
  the three violation levels and their examples, the place counts (79,453 in all; 54,501 restaurants; 12,633 food trucks, trailers
  and carts; 9,791 markets and bakeries), the 67 counties and the twice-daily check. The counts change as the state updates its records.
- Staged: the report lines in the opening are written in the style of a state inspection report and are not real records.
  The search results and the place "Tacos del Faro" are invented, as are their addresses and scores. Any match with a real business is unintended.
- The search bar, results list and place card are reconstructions of the site's interface, not screen captures.

## Credits

- Logo, map and shoreline artwork: wouldyoueathere.com.
- Typeface: Public Sans, SIL Open Font License 1.1.
- Music and sound effects: original, synthesised in `score.py`. No third-party recordings.
- Direction guides and compositing functions: Cinetic Studio by Leonxlnx, MIT.
