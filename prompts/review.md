Review the draft against the public specification and visible tests. You have read-only access to the supplied snapshot. Report at most three independent defects with a concrete example for each. Use the supplied task-specific JSON input and output schema. State the observable problem without naming any model. Do not write a replacement patch. Return a JSON array of objects with exactly these fields.

- `claim` is a single sentence describing a violated requirement.
- `args` is a valid array of arguments under the public task schema.
- `expected` is the exact typed JSON result required by the public specification.

Return [] if you find no supported defect. Supply data only. Exclude source code, commands, implementation suggestions, and commentary outside the array.
