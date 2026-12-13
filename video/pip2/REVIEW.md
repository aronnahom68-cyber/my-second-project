# REVIEW: Pip, "I rebuilt myself 4 times" (v2)

## Creative calls
- Built storyline A (see STORYLINES.md). B ("day 1 vs day 100") and C ("the interview") were not built.
- Kept the reference's four material worlds, its pixel creature, its HUD readout and its pixel-dissolve
  transitions. Added a story the original did not have: Pip changes itself to be noticed, and the gold
  heart (the core) dims in every world (HUD: 78 → 52 → 30 → 10%). In a grid of identical copies one heart
  relights, the camera dives into it on the music's drop, and the four skins peel off on the next four
  piano notes.
- Frame 0 is the thumbnail and the hook: Pip cut into four worlds under "I rebuilt myself 4 times".
- Music: Mixkit #614 "Silent Descent" (free, no attribution required), cut from 43.9 s so its drop at
  69.5 s lands on the dive (film 25.58 s). Every transition sits on a measured piano onset (0.42, 0.86,
  1.58, 2.87, 9.30, 13.14, 14.27, 19.99, 25.58, 25.94, 26.38, 26.78, 27.24 s).
- Effects: CC0 / Pixabay library files (paper flip, metal clang, vinyl scratch at the gear jam, glitch,
  riser, impact on the drop, whooshes on the peels).

## Fixed in review
- P0: a canvas clip leaked from a frame drawn before the art was built, so only the left quarter redrew.
  Every frame now waits for the build and resets the canvas.
- P0: a background formula ran into the title "so I became logic." It was moved out of the title band.
- P1: the math label sat under the heart. The label was moved down.
- P1: Pip's antenna hit the "except this." title at the top of the jump. The jump was lowered to 85 px and
  the title now leaves before the jump.
- P1: the closing line was held under 2 s. It is now held 2.4 s.

## Measured vs looked at
- `hyperframes check`: 0 errors. Layout, motion, contrast (9/9 AA) and audio all pass.
- 24 snapshot frames were read by eye.
- Sound: placement and loudness were measured. Nobody has listened to it.

- P1: the paint splash drops were flat ellipses. They are now brush-streak drops.
- P1: the lit heart in the grid was too small on a phone. It now grows 2.6x with a 40 px gold ring.

## Weakest shot and what I would do next
- The peel at 25.9–27.3 s: the skins fly off as flat cut-outs. A real 3D card-flip (with Three.js) would
  sell the moment harder.
- Warnings kept: stage.html is one 750-line file. The four worlds share one Pip rig, so splitting it
  would duplicate the rig.
