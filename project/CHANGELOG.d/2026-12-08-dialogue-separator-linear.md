# Avoid quadratic failed dialogue-separator scans

Both production and diagnostic separator expressions now reject restarting
inside a whitespace run. Search starts at the first non-whitespace body
character, and every successful match consumes its entire trailing whitespace
run. If a maximal leading run fails, no suffix can change the following dash
or required trailing whitespace. Match ordering and spans therefore remain
unchanged, including adjacent dashes sharing whitespace.

Python 3.13.5 exact-module regression: four tests passed, including 137,257
exhaustive short inputs, 2,000 seeded Unicode/layout inputs and two 130,000-space
controls. Isolated failed-run median (five calls, milliseconds): 1k 8.694/0.029,
2k 43.876/0.057, 4k 235.493/0.108 (old/new). These are separator scans, not
whole-book timings. Full repository CI and later acceptance remain pending.
The diagnostic's separate left-context computation is outside this change.
No profile, metric, schema, corpus or scientific gate changes.
