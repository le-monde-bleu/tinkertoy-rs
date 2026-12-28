"""Matched Edge builds, normal UART oracle and delayed ACK extension."""

from pathlib import Path as P
import sys, gzip

assert __debug__


def delayed(sock, record=None):
    rows = []

    def exchange(op, i, v, expected=None):
        tx = bytes((op, i, 0, v))
        if expected is None:
            expected = bytes((op | 128, i, 0, op))
        if expected is False:
            expected = bytes((255, i, 0, op))
        if sock is not None:
            sock.sendall(tx)
            data = b""
            while len(data) < len(expected):
                block = sock.recv(len(expected) - len(data))
                assert block
                data += block
            assert data == expected, (tx, data, expected)
        rows.append([tx.hex(), expected.hex()])

    for i in [10, 11]:
        for op, v in [(1, 0), (2, i), (5, 0), (3, 0), (4, 0)]:
            exchange(op, i, v)
        if i == 10:
            exchange(7, 10, 0, bytes([41, 10, 0, 10, 42, 10, 0, 0]))
    # The second result may be prepared but cannot be delivered before ACK.
    exchange(7, 11, 0, False)
    exchange(8, 11, 0, False)
    exchange(8, 10, 1, False)
    exchange(8, 10, 0, bytes([46, 10, 0, 0]))
    exchange(7, 11, 0, bytes([41, 11, 0, 11, 42, 11, 0, 0]))
    exchange(8, 11, 0, bytes([46, 11, 0, 0]))
    exchange(7, 11, 0, False)
    if record is not None:
        assert record == rows
    return rows


if __name__ == "__main__":
    assert sys.argv[1] in ("arm", "ia32")
    sys.argv.append("edge")
    base = P("target/n26run/apps.py").read_text()
    for mode in ["queue", "close"]:
        s = base.replace(
            '("recipes-" if extra', f'("{mode}-" if extra or not smoke'
        ).replace('"final26-"', '"equal26-"')
        s = s.replace(
            "flags = select(r, k)",
            """flags = select(r,k)
    if mode=="close":
        flags.append("closed-session")""",
        )
        s = s.replace(
            'opts = ["--features"',
            '''if "closed-session" in flags and "shift" in flags:
        reason="closed sessions have no notification queue"
    opts = ["--features"''',
        )
        s = s.replace(
            'rec["no_heap"] = True',
            """rec["no_heap"] = True
        out.with_suffix(".elf.gz").write_bytes(gzip.compress(image.read_bytes(),mtime=0))""",
        )
        s = s.replace(
            "return frames", 'rec["delayed"]=delayed(s)\n            return frames', 1
        )
        exec(compile(s, "edge26", "exec"), dict(mode=mode, gzip=gzip, delayed=delayed))
