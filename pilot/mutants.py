"""Single-fault alternatives to the trusted pilot references."""

# Each edit applies to a fresh copy of the reference, never to another variant.
_EDITS = {
    "pilot-001": {
        "earliest_revision": (
            "merge.py",
            'event["revision"] > current["revision"]',
            'event["revision"] < current["revision"]',
        ),
        "early_deletion": (
            "events.py",
            'yield from source',
            'yield from (event for event in source if not event["deleted"])',
        ),
        "inclusive_end": (
            "events.py",
            'event["tick"] < end',
            'event["tick"] <= end',
        ),
    },
    "pilot-002": {
        "later_wave_order": (
            "planner.py",
            "waves.append(sorted(wave))",
            "waves.append(wave)",
        ),
        "same_wave": (
            "planner.py",
            "ready.append(child)",
            "wave.append(child)",
        ),
        "duplicate_dependency": (
            "graph.py",
            "{dep for dep in prerequisites if dep not in done}",
            "[dep for dep in prerequisites if dep not in done]",
        ),
        "omit_blocked": (
            "planner.py",
            "return waves, sorted(unmet)",
            "return waves, []",
        ),
    },
    "pilot-003": {
        "requests_first": (
            "journal.py",
            'g["issue"], 0,',
            'g["issue"], 2,',
        ),
        "latest_expiry": (
            "allocator.py",
            '(g["expiry"], g["id"])',
            '(-g["expiry"], g["id"])',
        ),
        "missing_rollback": (
            "allocator.py",
            '    for grant, taken in debits:\n        grant["units"] += taken\n',
            "",
        ),
    },
    "pilot-004": {
        "reverse_conversion": (
            "units.py",
            "kg / KG_PER_LB",
            "kg * KG_PER_LB",
        ),
        "round_per_set": (
            "summary.py",
            "kilograms(item) for item in group",
            'Decimal(display(kilograms(item), "kg")) for item in group',
        ),
        "ignore_workout": (
            "records.py",
            'key = (item["workout"], item["exercise"])',
            'key = item["exercise"]',
        ),
    },
}


def variants(task_id: str, reference: dict[str, str]) -> dict[str, dict[str, str]]:
    """Build full module mappings, rejecting a missing or ambiguous edit site."""
    result = {}
    for label, (module, before, after) in _EDITS[task_id].items():
        source = reference[module]
        if source.count(before) != 1:
            raise ValueError(f"{task_id}/{label} needs exactly one match in {module}")
        result[label] = {**reference, module: source.replace(before, after, 1)}
    return result
