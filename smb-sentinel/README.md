# SMB Sentinel: AI for small business, in short videos

Vertical films (1080 × 1920, 60 fps, 20 to 30 seconds) for local small businesses, made entirely from code.

| Episode | Idea | Status |
| --- | --- | --- |
| 01 `ep01-one-job` | Start with one job | Made |
| 02 `ep02-every-review` | Answer every review | Made |
| 03 `ep03-never-paste` | What never to paste into AI | Made |
| 04 `ep04-missed-call` | The call after closing (missed-call text-back) | Made |
| 05 `ep05-fix-the-leak` | Fix the leak first: systems before marketing | Made |
| 06 | Ask your spreadsheet a question | Planned |
| 07 | Your website can answer at midnight | Planned |
| 08 | Always check before you send | Planned |

## Rebuild an episode

Needs Node with Playwright and Chromium, Python 3.10+ with `numpy scipy opencv-python-headless`, and FFmpeg.

```sh
cd smb-sentinel
for i in 0 1 2 3; do node render.js ep01-one-job frames $i 4 work & done; wait
python3 ep01-one-job/score.py work/audio
python3 compose.py work work/picture.mp4 --seconds 21.6 --cut 9.6:0.4:split:y:0.412 --cut 19.2:0.3:coarse:540:800
ffmpeg -i work/picture.mp4 -i work/audio/mix.wav -c:v copy -af volume=-0.9dB -c:a aac -b:a 256k \
  -movflags +faststart -shortest out/smb-sentinel-ep01-start-with-one-job.mp4
```

Episode 02 uses `--seconds 24 --cut 3.0:0.3:coarse:540:700 --cut 18.5:0.4:split:x:0.5 --cut 21.0:0.3:coarse:540:800`.
Episode 03 uses `--seconds 24 --cut 10:0.4:bands:x:8:-1 --cut 16.666667:0.4:split:y:0.785 --cut 20.666667:0.3:coarse:540:780`.
Episode 04 uses `--seconds 24 --cut 5.333333:0.4:split:x:0.5 --cut 9.066667:0.4:bands:y:7:1 --cut 17.066667:0.4:split:y:0.5 --cut 20.266667:0.3:coarse:540:800` and `volume=-0.5dB`.
Episode 05 uses `--seconds 24.733333 --cut 21.466667:0.4:bands:x:8:1` and `volume=-1.1dB`.

Every film opens on `cover.js`: a large hook over action already under way, because feeds preview a video with its
first frame. It also keeps words and content between y 285 and 1635, the part Facebook's feed shows. Each film
therefore starts partway into its timeline. Subtract the start from the seconds above and pass it to both steps:
`compose.py --start S` and `-ss S` before the audio input. Starts: 01 `1.8`, 02 `1.5`, 03 `0.6`, 04 `0`, 05 `2.8`.

Each episode folder holds `film.html` (scenes, words and timing) and `score.py` (its soundtrack).
`render.js` and `compose.py` are shared. `work/` and `out/` are not committed.

## Notes

- The logo, colours and fonts come from smbsentinel.co and are kept in `assets/brand/`.
- Episode 04's shop, businesses, text messages and call record are illustrations, not real customers.
- The reviews, reviewers, replies and the café owner "Rosa" in episodes 01 and 02 are invented examples.
- The customer names, order number, login and payment details in episode 03 are invented; phone numbers use the 555 range kept for fiction.
  Its settings screen is an illustration, not any particular AI tool's.
- Music and sound effects are original and synthesised in code. Typefaces: Newsreader and
  Hanken Grotesk (both SIL Open Font License 1.1).
- Compositing functions: Cinetic Studio by Leonxlnx (MIT).

## Episode 04 photographs

`ep04-missed-call/photos/` holds AI-generated stills (made with Higgsfield), prepared by `photos.py`. The people are
not real customers or staff, and those shots carry an "Illustration" label. `photos()` in `film.html` gives each shot
its own slot, so a video clip can replace the still. Cuts: `5.333333:0.4:split:x:0.5`, `9.066667:0.4:bands:y:7:1`,
`17.066667:0.4:split:y:0.5`, `20.266667:0.3:coarse:540:800`.
