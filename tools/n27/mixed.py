"""Build a stand-alone exported kit, drive real serial requests and audit ELF pruning."""

import sys, os, json, gzip, shutil, subprocess as sp, tempfile, hashlib
from pathlib import Path as P

sys.path[:0] = ["tools/n10", "target/n27run"]
from boot import board, measure, sha
import external as ext
from exclude import digest

assert __debug__
out = P("results/open-assembly/n27/mixed")


def oracle(log):
    pairs = []

    def event(op, i=0, v=0, key=None, value=0, ok=True):
        def pack(op, n, x):
            return bytes((op, n & 255, n >> 8, x)).hex()

        pairs.append(
            [
                pack(op, i, v),
                (
                    pack(op | 128, i if key is None else key, value)
                    if ok
                    else pack(255, i, op)
                ),
            ]
        )

    event(1, v=3, key=1)
    event(2, 1, 126, ok=False)
    event(2, 1, 79, value=79)
    event(3, 1, ok=False)
    event(5, key=1, value=81)
    event(6, 1, ok=False)
    event(12, 1)
    event(6, 1, value=1)
    event(6, 1, ok=False)
    event(8, 1, ok=False)
    # The log writer owns sample 1 across the next two terminal events.
    event(1, v=2, key=2)
    event(3, 2)
    event(2, 2, 44, ok=False)
    event(5, key=2, value=254)
    event(13, key=1, value=1)
    event(1, v=2, key=3)
    event(4)
    event(5, ok=False)
    event(4)
    event(5, key=3, value=253)
    event(1, v=2, key=4)
    event(2, 1, 3, ok=False)
    event(2, 4, 5, value=5)
    event(5, key=2, value=7)
    event(12, 2)
    if log:
        event(6, 2, ok=False)
        event(13, key=2, value=1)
    event(7, 2, ok=False)
    event(7, 1, ok=log)
    event(9, 1, ok=log)
    event(9, 1, ok=False)
    event(11, 1, ok=False)
    event(10, 1, ok=False)
    event(8, 1, ok=log)
    event(10, 1, ok=log)
    event(11, 1, value=81, ok=log)
    event(11, 1, ok=False)
    event(6, 2)
    event(13, key=2)
    event(7, 2, ok=log)
    event(8, 2, ok=log)
    event(10, 2, ok=log)
    event(11, 2, ok=False)
    event(9, 1, ok=False)
    event(9, 2, ok=log)
    event(11, 2, value=7, ok=log)
    return pairs


def command(cwd, *args):
    r = sp.run(
        args,
        cwd=cwd,
        text=True,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        errors="replace",
        env=dict(os.environ, CARGO_TARGET_DIR=str(root / "test")),
    )
    assert r.returncode == 0, r.stdout[-1200:]
    return r.stdout


def build(a, flags):
    cache = root / ("cache-" + a)
    ext.cargo(
        node,
        "build",
        "--frozen",
        "--release",
        "--target",
        ext.targets[a],
        *flags,
        extra={"CARGO_TARGET_DIR": str(cache)}
    )
    return cache / ext.targets[a] / "release/station"


def measure_one(a, log):
    key = a + ("-log" if log else "-plain")
    flags = ["--features", "log"] if log else []
    w = P("target/mixed27-" + key)
    w.mkdir(exist_ok=True, parents=True)
    f = w / "monitor.elf"
    shutil.copyfile(build(a, flags), f)
    pairs = oracle(log)
    with board.device(w.name, "monitor") if a == "arm" else board.pc("edge", f) as sock:
        sock.settimeout(25)
        board.receive(sock, b"N27!")
        for tx, rx in pairs:
            sock.sendall(bytes.fromhex(tx))
            try:
                board.receive(sock, bytes.fromhex(rx))
            except Exception as err:
                raise AssertionError((key, tx, rx)) from err
    info = dict(sha=sha(f), loaded=digest(f), sizes=measure(f, a), pairs=pairs)
    print(key, info["sizes"], flush=True)
    (out / (key + ".elf.gz")).write_bytes(gzip.compress(f.read_bytes(), mtime=0))
    if a == "arm":
        (out / (key + ".ram.gz")).write_bytes(
            gzip.compress(f.with_suffix(".ram").read_bytes(), mtime=0)
        )
    return info


def prune(a):
    # Modify the actual Channel implementation, not the downstream feature gate.
    p = root / "src/contracts/transfer.rs"
    old = p.read_bytes()
    probe = P("tools/n22/probe/target/debug/n22-probe.exe").resolve()
    lines = old.decode().splitlines(keepends=True)
    sites = []
    for line in sp.check_output(
        [probe, "src/contracts/transfer.rs"], cwd=root, text=True
    ).splitlines():
        if line.startswith("@"):
            continue
        i, j, kind, name = line.split()
        if kind == "body" and name in (
            "submit",
            "give_back",
            "advance_device",
            "poll",
            "bytes",
            "stop",
        ):
            sites.append((int(i) - 1, int(j), name))
    assert len(sites) >= 6
    for i, j, _ in sorted(sites, reverse=True):
        assert lines[i][j] == "{"
        lines[i] = (
            lines[i][: j + 1]
            + " core::hint::black_box(727000123u32); "
            + lines[i][j + 1 :]
        )
    try:
        p.write_bytes("".join(lines).encode())
        for suffix, flags in [("-plain", []), ("-log", ["--features", "log"])]:
            row = rows[a + suffix]
            row["sites"] = sites
            row["probe"] = digest(build(a, flags))
            assert (row["probe"] == row["loaded"]) == (not flags)
    finally:
        p.write_bytes(old)


if __name__ == "__main__":
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mixed27-", dir=P.home()) as tmp:
        root = P(tmp)
        assert not root.is_relative_to(P.cwd())
        base = root / "tools/n27"
        client = base / "client"
        node = base / "node"
        for folder in (
            "src",
            "components/fixed",
            "components/scan",
            "components/control",
            "assembly",
            "platforms/arm/board",
            "platforms/ia32",
            "systems/common",
            "tools/n27/client",
            "tools/n27/writer",
            "tools/n27/node",
        ):
            shutil.copytree(
                folder,
                root / folder,
                ignore=shutil.ignore_patterns(".git", "target", "cargo-home"),
            )
        shutil.copytree("examples/n15/.cargo", node / ".cargo")
        shutil.copyfile("board.ld", root / "board.ld")
        (root / "Cargo.toml").write_text(
            P("Cargo.toml").read_text().split("[[example]]")[0]
        )
        rows = {
            "kit": {
                p.relative_to(root).as_posix(): sha(p)
                for p in root.rglob("*")
                if p.is_file()
            }
        }
        for log in (False, True):
            for a in ["arm", "ia32"]:
                rows[a + ("-log" if log else "-plain")] = measure_one(a, log)
        for a in ("arm", "ia32"):
            prune(a)
        for log in (False, True):
            flags = ["--features", "log"] if log else []
            for name, cmd in [
                ("host", ["cargo"]),
                ("miri", ["cargo", "+nightly-2025-02-01", "miri"]),
            ]:
                text = command(
                    client,
                    *cmd,
                    "test",
                    "--frozen",
                    "--lib",
                    *flags,
                    "--",
                    "--test-threads=1"
                )
                assert "1 passed; 0 failed" in text
                rows[name + str(log)] = [
                    l for l in text.splitlines() if l.startswith("test serial")
                ]
        (out / "records.json").write_text(
            json.dumps(rows, indent=2) + "\n", newline="\n"
        )
