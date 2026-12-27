# SMB Sentinel: AI for small business, in short videos

Vertical films (1080 × 1920, 60 fps, 20 to 30 seconds) for local small businesses, made entirely from code.

| Episode | Idea | Status |
| --- | --- | --- |
| 01 `ep01-one-job` | Start with one job | Made |
| 02 `ep02-every-review` | Answer every review | Made |
| 03 | What never to paste into AI | Planned |
| 04 | Ask your spreadsheet a question | Planned |
| 05 | Your website can answer at midnight | Planned |
| 06 | Always check before you send | Planned |

## Rebuild an episode

Needs Node with Playwright and Chromium, Python 3.10+ with `numpy scipy opencv-python-headless`, and FFmpeg.

```sh
cd smb-sentinel
for i in 0 1 2 3; do node render.js ep01-one-job frames $i 4 work & done; wait
python3 ep01-one-job/score.py work/audio
python3 compose.py work work/picture.mp4 --seconds 21.6 --cut 9.6:0.4:split:y:0.396 --cut 19.2:0.3:coarse:540:800
ffmpeg -i work/picture.mp4 -i work/audio/mix.wav -c:v copy -af volume=-0.9dB -c:a aac -b:a 256k \
  -movflags +faststart -shortest out/smb-sentinel-ep01-start-with-one-job.mp4
```

Episode 02 uses `--seconds 24 --cut 3.0:0.3:coarse:540:700 --cut 18.5:0.4:split:x:0.5 --cut 21.0:0.3:coarse:540:800`.

Each episode folder holds `film.html` (scenes, words and timing) and `score.py` (its soundtrack).
`render.js` and `compose.py` are shared. `work/` and `out/` are not committed.

## Notes

- The SMB Sentinel shield, colours and the line "Plain help with AI for small business." are provisional designs made for
  these films, not an existing brand kit. Swap them in `film.html`.
- The reviews, reviewers, replies and the café owner "Rosa" in episodes 01 and 02 are invented examples.
- Music and sound effects are original and synthesised in code. Typeface: Public Sans (SIL Open Font License 1.1).
- Compositing functions: Cinetic Studio by Leonxlnx (MIT).
