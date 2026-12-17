"""Historical fixes to four independent number formatters."""

REPO = "python-humanize/humanize"

_FILES = {"pkg/number.py": "src/humanize/number.py", "pkg/i18n.py": "src/humanize/i18n.py"}

CASES = [
    {
        "name": "mixed-fraction",
        "commit": "08cf2c3026cfd7c553e397e1d91ea069eb2a4978",
        "files": _FILES.copy(),
        "adapter": "from pkg.number import fractional\n\ndef solve(case):\n    return fractional(case)\n",
        "brief": (
            "Input is a JSON number between -10000 and 10000 inclusive. Convert it to a Python "
            "float, truncate toward zero to obtain the integer part, and approximate the signed "
            "remainder using Fraction(remainder).limit_denominator(1000). Return their sum as "
            "a string in reduced mixed-number form. Use plain decimal integers for whole results, "
            "'n/d' for proper fractions, and 'w n/d' for other magnitudes. For negative results "
            "put a single minus sign at the beginning."
        ),
        "visible": [[3.25, "3 1/4"], [-0.75, "-3/4"]],
        "hidden": [[0, "0"], [8.99999, "9"], [-6.99999, "-7"]],
        "evidence": "tests/test_number.py::test_fractional",
        "focus": ["fractional", "_format_not_finite"],
    },
    {
        "name": "metric-display",
        "commit": "e46732ed235019682b7bfc6c44443e247b332e95",
        "files": _FILES.copy(),
        "adapter": "from pkg.number import metric\n\ndef solve(case):\n    return metric(case, 'W')\n",
        "brief": (
            "Input is a nonzero JSON integer with absolute value at most 999999999. Return the "
            "power in watts as a string with exactly three significant digits, a space, and "
            "one of W, kW, MW or GW. These units equal 1, 1000, 1000000 and 1000000000 watts "
            "respectively. Choose the unit that gives an absolute coefficient in [1, 1000) "
            "after rounding. Use Python fixed-point float formatting of the scaled amount "
            "with trailing zeros as needed. Do not include a decimal point for three integer "
            "digits. Inputs exactly halfway between two three-significant-digit results are excluded."
        ),
        "visible": [[4500, "4.50 kW"], [-123400000, "-123 MW"]],
        "hidden": [[9998, "10.0 kW"], [-99990, "-100 kW"], [9998999, "10.0 MW"]],
        "evidence": "tests/test_number.py::test_metric",
        "focus": ["metric", "scientific", "_format_not_finite"],
    },
]
