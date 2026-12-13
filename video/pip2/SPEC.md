# SPEC: Pip, "I rebuilt myself 4 times"

GOAL:    the viewer feels Pip lose itself, then gets the relief of the line "the real you never changes"
         and follows for part 2.
OUTPUT:  HyperFrames, 1080 x 1920, 30 fps, vertical for TikTok, Reels and Shorts.
TIME:    32.0 s x 30 = 960 frames. Music: Mixkit #614 "Silent Descent" (Eugenio Mininni, Mixkit free licence,
         no attribution), from track 43.9 s, so its drop (track 69.5 s) lands at film 25.6 s.

LOOK (the reference's art direction, one medium per world; the palette and type stay the same across worlds)
- Pip: body 640 x 440 px at the centre (540, 880). A pixel antenna (24 x 70 px stem plus a 70 x 56 px block).
  Two tall eyes, 44 x 120 px. Four legs. The core heart is 46 px wide, #FFC428 with a #8A5200 outline.
  It is identical in every world: it is the only thing that never changes.
- Plain Pip: #D97757 flat pixels on #050505. Black glass floor from y = 1240 px, mirrored reflection at
  28% → 0 opacity over 260 px.
- Logic world: paper #F2F1EC, 30 px grid #DCDBD5, 150 px grid #C6C5BE. Grey solids #8E8E8E / #3A3A3A.
  Body: an ink collage, white glyphs 18–80 px on #0B0B0B, 28% of glyphs on white tiles.
  Label plate #D97757 with "e^iπ+1=0". Arms "∋ ∈" and legs "π π", ink #0B0B0B.
- Machine world: steel ground with a radial gradient #5A5A5E → #26262A. Gears are cached sprites with a
  bevel highlight (+45 lightness) and a drop shadow (4, 6 px, 0.6). One orange gear #E0602E.
  Wrench arms, spring legs, a conveyor at y = 1250.
- Art world: impasto strokes, 3–7 px wide and 10–22 px long, along a swirl flow field; 42k strokes cached
  at build. Palette #162E78, #2346A0, #3C69BE, #6496D7, #96BEE6, moon and stars #F8CD3C. A cypress
  #1B3119. The body is painted with an orange swirl #EB7828. Moon arms and paintbrush legs.
- Code world: phosphor #3CFF82 on #03100A. A receding frame tunnel and glyph rain at 8% density.
  Brace arms "{ }" and trapezoid legs.
- Type: Montserrat 900. Titles 76 px, line-height 1.02, tracking -1.5 px. Ink #FFFFFF with a hard shadow
  0 5 px 0 #000 and a 0 0 30 px rgba(0,0,0,.55) halo for legibility on busy worlds. One accent word per
  line in #FFC428. The HUD uses IBM Plex Mono 26 px.

MOTION
- Title entrance: per word, blur 8 → 0 px and opacity 0 → 1 over 0.16 s, words 0.07 s apart, no translate.
  Exit: blur 0 → 10 px and opacity 1 → 0 over 0.2 s, all at once. Landed titles hold dead still.
- Character: idle breath 1.6% scale at 0.55 Hz (acting). A blink every 2.7–3.4 s. Eyes look at whatever
  happens next. Mood changes go through anticipation → squash → settle.
- Camera: arrivals on expo.out, moves on power2.inOut, zoom-throughs on power3.in.
- Transitions (five kinds, each with a cause): slot roll plus whip (hook); paper page sweep with an orange
  edge line (into logic); gear jam plus a tilt-and-shear wipe (into machine → art via a paint splash);
  pixel dissolve (into code); zoom through the heart (payoff).

SHOTS
| # | time | hero move | reads | sound |
|---|------|-----------|-------|-------|
| 1 | 0.0–1.6 | 4 world slices roll twice, then whip out left and right | "I rebuilt myself / 4 times" | piano bed in; whoosh at the whip |
| 2 | 1.6–3.4 | plain Pip alone, looks down, small sad squash | "I was plain. / nobody noticed." | — |
| 3 | 3.4–9.0 | page sweep in; equations write; body twists into a Möbius strip at 6.0–7.6 | "so I became / logic" → "felt smart. / felt empty." | paper flip; pencil |
| 4 | 9.0–14.4 | gears accelerate 1x → 4x; heart dims; orange gear jams at 13.6 | "so I became / a machine" → "worked nonstop. / felt nothing." | metal clang at the jam |
| 5 | 14.4–19.8 | paint splash wipe; body melts into the ∞ ribbon at 16.6–18.6 and reforms | "so I became / art" → "beautiful. / still not me." | swell |
| 6 | 19.8–25.6 | pixel dissolve; code types; zoom out to a grid of copies (22.4–24.4); one heart lights (24.6); dive (25.1–25.6) | "so I rewrote / my own code" → "which one / is me?" | glitch; heartbeat |
| 7 | 25.6–28.6 | the four skins peel off on beats (code, paint, steel, ink); plain Pip, heart blazes | "everything changed / except this" | the music drop, impact |
| 8 | 28.6–32.0 | Pip smiles (eyes squint), reflection; the line lands and holds | "the real you / never changes" + "follow for part 2" | music resolves, fade 1.5 s |

BANNED: titles sliding or bouncing; every world entering the same way; generic purple gradients; floating
particles as decoration; small Pip in an empty frame (the hero is at least 55% of the width).
QA: frames 0, 1.0, 2.5, 4.5, 7.0, 11.0, 13.7, 16.0, 17.6, 21.0, 23.5, 24.8, 26.5, 30.5.
