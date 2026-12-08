# Avoid quadratic failed sentence-boundary scans

Guard the text-v1 terminator expression against restarting inside a maximal
punctuation run. A suffix of a failed run has the same following closers and
whitespace/end condition. Preserve normalization, spans, offsets, profile IDs,
and all metric definitions. Differential regression coverage uses the previous
expression plus long positive/negative controls. Local isolated exact-module
tests passed; full repository CI and separate acceptance remain required.
