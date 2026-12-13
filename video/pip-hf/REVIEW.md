# Pip wears the world, v2: review notes

The finished film is `video/pip_v2.mp4`: 21.5 s, 1080 x 1920, 30 fps, with sound. The v1 draft is kept unchanged
next to it (`video/pip_worlds.mp4`, `video/make_pip.py`).

This is fan-style work in the style of the "AI mascot wears art styles" trend. Pip is an original character (antenna,
gold heart core). It uses no logos and does not claim to be from any company.

## How it is built

- **HyperFrames** composition (`index.html`). One canvas clip, three text clips and two audio lanes.
- **Five worlds** are painted on 2D canvas, one file each in `assets/engine/`: plain, math paper, steel machine,
  oil paint and terminal. A director (`director.js`) decides what is on screen at time t.
- **A WebGL pass** (`gl.js`) does the transitions and the finish:
  - transitions: slot-reel motion blur, swirl vortex, ASCII scan, CRT collapse
  - finish: shock ripple, chromatic split, bloom, grain, vignette, camera punch
- Everything is a pure function of time (seeded random, closed-form springs), so every frame renders the same every
  time.
- **Sound** comes from `tools/mix_audio.py`. It builds `assets/audio/music.wav` and `assets/audio/sfx.wav` from the
  generated loops and effects in `assets/audio/raw/`.

## The review: what was weak, and what changed

I reviewed it as a hostile senior designer: frame by frame at 10 fps, section by section.

| Where | Problem | Fix |
|---|---|---|
| 0.35–1.5 s, the hook | The slot-reel roll was made of ghosted, semi-transparent copies. It read as mud, in the most important second of the film. | The reels now get real vertical motion blur on the GPU (180° shutter, 28 taps), plus drum shading and a glint band. |
| 1.5–1.8 s | The reel separators and the last reel's bounce popped when the full frame took over. | The bounce tapers to exactly 0, and the separators fade out (and fade back in for the re-roll). |
| 1.7–1.9 s | The hook text was still fading while Pip jumped into it. | The lock's shock ripple now blows the words off, nearest word first. It is faster and done by 1.84 s. |
| 3.4–4.9 s, math | Dead stretch: Pip stood still and only small formulas typed. A swipe risk. | On the beats, the glyph collage re-deals itself in a wave out of the heart (split-flap flips). The arms flick on every beat, the camera takes the kick, and it pushes in to build toward the compass. Paper riffle sounds go with each wave. |
| 6.4–9.0 s, mech | Static camera, small Pip, nothing on the beat. | The wall's clockwork ticks one ratchet step per beat with overshoot. The camera creeps toward the core and then hits the hard push. There is a beat punch. |
| 10.9–13.2 s, art | A beautiful painting where nothing happened. | The stars swell on every kick, chased star to star. Pip sways into the beat. The camera pushes in slowly with a beat punch. |
| 17.05–17.5 s, the gold dot | Fine, but flat. | The dot beats twice (ba-dum) with a soft low thump, under a riser, into the slam. |

## Sound: measured, not heard

I cannot listen. Every number below was measured. Please judge it with your ears.

- **Music bed.** Two generated 120 BPM synth arps carry the tune: most of their energy is at 150–3000 Hz, so they play
  on a phone. Under them are two generated kick loops, saturated so the kick shows up on a phone speaker.
- **Arrangement:**
  - 0–2 s: the arp is muffled behind the reels.
  - 2.0 s: the drop. The kick lands as Pip leaves the ground.
  - 10.0 s: the second arp and a busier kick take over for paint and code.
  - 17.05 s: silence for the gold dot, then the slam at 17.5 s.
  - 20.35 s: the re-roll muffles the bed back into the hook's state, so the loop is seamless.
- **Effects:**
  - Each effect's peak lands one frame after its picture.
  - The bed ducks 5 dB under the three big hits.
  - Montage cuts each play a sliver of that world's own sound: paper, latch, paint, glitch.
- **Levels:** −13.9 LUFS integrated and −1.4 dBTP true peak. A shared limiter covers both lanes. The HyperFrames audio
  check passes.
- **Credits:** music generation needs a paid plan, which this account does not have. Everything came from the sound
  effect generator: 12 calls, 2,400 credits in total.
- **TikTok sound:** to put a trending sound on it, upload `pip_v2.mp4` and lower "Original sound" in TikTok's sound
  mixer. The effects still carry the hits.

## Check results (`hyperframes check`)

- lint, runtime, layout, motion, contrast, craft and audio: all OK.
- Notes left on purpose:
  - `line_unread` on the last 0.45 s ("PAUSE ON YOUR FAVORITE" fading back in). The film loops. The same words hold
    from frame 0 to 1.72 s, so across the loop they are on screen about 2.1 s.
  - `canvas_content_at_edge`: the worlds are full-bleed by design.
  - `timeline_track_too_dense` (4 timed elements): a style hint, not an error.

## Privacy

HyperFrames telemetry was turned off (`hyperframes telemetry disable`), and the usage beacon was not sent.

## Re-render

```bash
cd video/pip-hf
python3 tools/mix_audio.py            # only if the sound changes
npx --yes hyperframes@0.10.40 check
npx --yes hyperframes@0.10.40 render -q looks -o ../pip_v2.mp4
```
