zero = (0, "free", False, 0, "free")


def transition(state, b, small):
    t, s, r, w, p = state
    op = b >> 4
    g = b & 7
    if op in (0, 1) and (small or (t == g and s == "live")) and r == bool(op):
        r = not r
    elif small:
        return state, False
    elif op == 2 and s == "free" and g > t:
        t, s = g, "live"
    elif op == 3 and s == "live" and g == t and not r:
        s = "dead"
    elif op == 4 and s == "dead" and g == t:
        s = "free"
    elif op == 5 and p == "free" and g > w:
        w, p = g, "out"
    elif op == 6 and p == "out" and g == w:
        p = "cancel"
    elif op == 7 and p in ("out", "cancel") and g == w:
        p = "stop"
    elif op == 8 and p == "stop" and g == w:
        p = "free"
    elif op == 9 and p == "out" and g == w:
        pass
    else:
        return state, False
    return (t, s, r, w, p), True


def reference(data, small):
    states = [zero, zero]
    for b in data:
        i = b >> 3 & 1
        states[i], ok = transition(states[i], b, small)
        yield (128 if ok else 64) + (b & 15)


commands = bytes.fromhex(
    "21 29 01 01 31 09 41 11 31 41 22 01 02 19 39 49 51 59 91 61 91 81 52 71 81 52 91 71 82 92 72 82 12 32 42 79 89 ff"
)
