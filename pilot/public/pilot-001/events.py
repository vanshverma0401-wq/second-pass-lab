def records(sources):
    for source in sources:
        yield from source


def in_window(event, start, end):
    return start <= event["tick"] < end
