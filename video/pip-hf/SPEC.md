# PIP WEARS THE WORLD — v2 spec

GOAL:   The viewer can't look away for 21 s, then rewatches to "pause on their favourite" (comments + loop).
OUTPUT: HyperFrames, 1080 x 1920, 30 fps, H.264 + AAC.
TIME:   21.5 s x 30 = 645 frames. Music grid 120 BPM = 15 frames a beat, 60 frames a bar. Cuts and world changes land on bars.

## LOOK (one character, four media, each a real medium with its own rules)

Character: Pip. Blocky pixel creature, body 1.00 x 0.68 U (U = 600 px in normal shots, 56% of frame width),
antenna stem 0.05 x 0.13 U + head 0.13 U square, two eyes 0.065 x 0.20 U, two side arms, legs per world,
GOLD HEART core #FFC428 at (0.5, 0.70) of the body, identical in every world: the one thing that never changes.

| World | Ground | Body | Arms / legs | Medium rules |
|---|---|---|---|---|
| MATH (paper) | #F2EFE6 paper, 24 px grid #E2DED3, 120 px grid #CFC9BA, fibre noise 5% | #0D0D0D with ~150 white glyphs + 20% white tiles with black glyphs, collage | `∋ ∈` arms, two `π` legs, all #0D0D0D | ink on paper: things are drawn (stroke reveals), stamped (scale 1.6 -> 1, 2 f), or slapped on (from 3.5x). Accent: one salmon label #D97757 |
| MECH (steel) | #1E2024 -> #34373D radial key from top-left, gear sprites at 3 depths (blur by depth) | brushed steel plate (#D0D3D8 -> #7E848C), black recess, meshing gears, orange drive gear #E2662F | wrench arms, coil-spring legs | metal: conic brushed sheen, 2 px bevel highlights, contact shadows 0.5 alpha, sparks with gravity |
| ART (oil paint) | flow-field brush strokes (14k), palette #142A6E #22489E #3D6FC2 #6E9AD8 #BCD3EC, stars #F4D35E | painted swirl, orange core spiral #E8742A | crescent-moon arms, paintbrush legs | paint: everything is a stroke; strokes advect along the field; outlines boil at 12 fps |
| CODE (terminal) | #020A05, z-tunnel of frames, code columns on walls | #04190C panel, #3CFF82 frame 6 px, typed code | `{ }` arms, trapezoid legs | phosphor: scanlines 3 px @ 18%, barrel 0.06, bloom only here (the reference's medium) |
| PLAIN | #121010 warm black + 8 px pixel grid #1C1817 | flat salmon #D97757 | block arms and legs | the "source sprite" |

Type: Archivo Black 400 for the two hook lines, 118 px / 0.92 line-height / -1% tracking, #FFFFFF with 10 px hard shadow #0D0D0D.
Formulas EB Garamond 500 italic. Code JetBrains Mono 500 26 px. Math glyphs DejaVu Serif/Sans (only family with the symbols).
Post (WebGL, every frame): grain 4% (seeded per frame), vignette 18%, chromatic split 0-14 px on hits only, camera shake on impacts only (decays in 8 f).

## MOTION

- Arrivals: expo.out (long tail), 8-12 f. Exits/zooms through: power3.in, 6-10 f. Camera: power2.inOut.
- Pip acting: anticipation (squash 0.88/1.10, 4 f) -> action (stretch 1.10/0.90) -> land (squash 0.84/1.14) -> settle spring damping 0.5, 12 f. Head (antenna) lags body by 2 f; left/right arms offset 3 f; eyes blink at irregular times (seeded).
- Glyph slam: 150 glyphs, stagger 1 f each in 6 bursts, each from 3.5x scale + 0.4 rad spin to rest, 7 f expo.out.
- Gears: angular speed ramps 0.4 -> 6 rad/s over the world (power2.in).
- One visible spring per world, on Pip only.

## SHOTS

| Frames | Shot | Hero move | Read | Sound | Hand-off |
|---|---|---|---|---|---|
| 0-59 | HOOK | Pip split in 4 vertical strips, each a different world, strips roll like a slot machine (0.1 s a roll), decelerate, lock on PLAIN at f45 with an impact + shock ripple | "PAUSE ON / YOUR FAVOURITE" on screen from f0 | beat_1 starts f0; impact f45 | Pip crouches (anticipation) f48-59 |
| 60-179 | MATH | Pip jumps; 150 glyphs slam onto the body from 3.5x; arms snap; π legs plant (squash); sine wave + wireframe icosahedron draw; formula label stamps f120 | — | paper slaps on bursts, beat | compass draws a circle around Pip f150-165, teeth extrude, gear fills frame f165-179 (mask) |
| 180-299 | MECH | gear-iris opens onto steel; springs compress on landing; gears spin up; sparks; push-in to the orange drive gear f270-299 (power3.in) | — | gears SFX f180, whoosh f282 | drive gear spin becomes SWIRL VORTEX shader f285-305 into the sky's spiral |
| 300-419 | ART | vortex unwinds into the painting; strokes flow; stars ring; Pip in paint, outline boils; slow camera rise | — | paint swoosh f300 | ASCII scan f395-425: the painting is re-sampled into green glyphs, top to bottom |
| 420-509 | CODE | glyphs settle into the terminal; Pip's panel types its code (core line in gold); tunnel rushes forward | `core = #FFC428 // never changes` (diegetic) | glitch f420 | CRT power-off f510-524: squeeze to a line, to a dot = the gold heart |
| 510-524 | BREATH | dot holds, music cut to silence | — | CRT zap then silence 0.3 s | dot explodes into montage |
| 525-584 | MONTAGE | hard cuts through the 4 worlds, same pose, 6 f -> 4 f -> 3 f a cut, zoom punch 1.06 + chroma on each | — | impact f525, full beat, glitch takes rotated | slam to PLAIN f585 |
| 585-644 | END / LOOP | PLAIN Pip heart beats twice; "WHICH ONE / DID YOU GET?"; f630 the body splits into 4 strips again = frame 0 | text f588-640 | impact f585 | loops into f0 |

## BANNED (this film)

- Black void with small floating things: Pip is >= 55% of frame width in every world shot; every world has a ground with texture.
- HUD chrome, counters, progress bars, scene labels, corner labels (v1 had a terminal HUD and a progress bar: removed). The only terminal text is inside the CODE world.
- Glow/bloom outside CODE; decorative particles (sparks only where gears grind).
- Everything fading/sliding up; crossfades between worlds (every seam is caused: compass -> gear iris, gear -> vortex, paint -> ASCII, CRT -> dot).
- Titles moving after they land; breathing loops on text.
- Same transition twice.

## QA frames

f0 (thumbnail: strips + hook text readable at 360 px), f45 (lock + ripple), f100 (math collage complete), f172 (gear iris mid), f240 (mech, sparks), f292 (vortex mid), f360 (painting), f410 (ASCII mid-scan), f470 (code), f517 (dot), f540 (montage), f610 (end text), f644 (matches f0).
