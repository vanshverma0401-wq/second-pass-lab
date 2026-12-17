# Timeline seeking

Task ID `seek`

Repair `seek_frame(ticks, position)` in `target.py`. A player can render a frame
only after its timestamp has been reached. Several frames may have the same
timestamp. Within a timestamp, later frames supersede earlier ones.

- `ticks` is a nondecreasing list of nonnegative integer timestamps. It can be empty.
- `position` is an integer in the same units and may be negative.
- Return the zero-based index of the **last** frame at or before `position`.
  Return `None` when no frame qualifies.
- Preserve the input. Each seek should take logarithmic time and constant
  extra space, even when many timestamps are equal.

Use the Python standard library. Keep the public signature and edit only
`target.py`. Run `python3 -m unittest test_visible` from the task directory.
