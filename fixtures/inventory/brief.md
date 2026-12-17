# Stock reservation

Task ID `inventory`

Repair `reserve(stock, order)` in `target.py`. An order can combine requests
from several departments. Every line must ship together.

- `stock` is a dictionary mapping case-sensitive item names to nonnegative
  integer counts. Missing items have zero available units.
- `order` is a list of pairs `(item, units)`. Names are strings, quantities are
  positive integers and names may repeat, even on nonadjacent lines.
- If **all** requested units are available, deduct them from the original
  dictionary and return `True`. Keep existing keys whose quantity becomes zero.
- Otherwise return `False` and leave the entire dictionary exactly as received.
- An empty order succeeds. Never change the order list.

Inputs meet these type and value constraints. Use the Python standard library.
Keep the public signature and edit only `target.py`. Run
`python3 -m unittest test_visible` from the task directory.
