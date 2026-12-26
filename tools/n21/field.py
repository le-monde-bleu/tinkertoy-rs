"""Run the external Cargo project; use the repository only as test equipment."""

import json, sys, shutil, os, stat, gzip, itertools
from pathlib import Path as P

sys.path[:0] = ["tools/n12", "tools/n10"]
import observe as obs, external as ext
from boot import board, measure

assert __debug__
lab = P(sys.argv[1]).resolve()
kit = lab / "kit"
client = lab / "client"
root = P("results/open-assembly/n21")
a = sys.argv[2]
renamed = "--rename" in sys.argv
if renamed:
    import tempfile

    tmp = tempfile.TemporaryDirectory(prefix="station-north-", dir=lab)
    folder = P(tmp.name)
    for f in [
        "Cargo.toml",
        ".cargo/config.toml",
        "application/Cargo.toml",
        "application/src/lib.rs",
        "meter/Cargo.toml",
        "meter/src/lib.rs",
        "alarm/Cargo.toml",
        "alarm/src/lib.rs",
    ]:
        (folder / f).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(client / f, folder / f)
    client = folder
    for f in ["Cargo.toml", "application/Cargo.toml", "application/src/lib.rs"]:
        path = client / f
        text = (
            path.read_text()
            .replace("river-station", "upstream-observer")
            .replace("meter-app={path", 'readings={package="meter-app",path')
            .replace("meter-app/", "readings/")
            .replace("meter_app::", "readings::")
        )
        path.write_text(text, newline="\n")
    ext.cargo(client, "generate-lockfile", "--offline")
out = root / (("renamed-" if renamed else "external-") + a)
out.mkdir(exist_ok=True, parents=True)


def save(file, data):
    file.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", newline="\n")


before = ext.inventory(kit)
assert kit.is_relative_to(P.home()) and not kit.is_relative_to(P.cwd())
for file in before:
    assert not set(P(file).parts) & {
        "apps",
        "examples",
        "target",
        ".git",
        "sdk",
        "build.rs",
    }
    assert not (kit / file).stat().st_mode & stat.S_IWRITE
    assert b"LEVEL_RECEIPT" not in (kit / file).read_bytes()
save(out / "package.json", before)
target = ext.targets[a]


def build(flags, reason=None):
    opts = ["--features", flags] if flags else []
    return ext.cargo(
        client,
        "build",
        "--frozen",
        "--release",
        "--target",
        target,
        *opts,
        reason=reason,
        extra={
            "CARGO_TARGET_DIR": str(lab / a),
            "CARGO_HOME": str(lab / ("empty-" + a)),
        }
    )


def wire(mode, stats):
    if mode == "meter":
        return [["", "99"]]
    if mode in ("alarm", "fifo"):
        frames = [["", "77"]]
        for _, rx in json.loads(
            (P("results/paper/r23/downstream") / a / "thermal/frames.json").read_bytes()
        )[1:]:
            if mode == "fifo" and len(rx) == 32:
                rx = rx[16:] + rx[:16]
            frames.append([rx[8:10], rx])
        return frames
    frames = [["", "7303"], ["ff", "ff"]]
    for i, (x, y) in enumerate(obs.history(obs.levels, stats)[1:], 1):
        frames.append([x, y[:4] + bytes([3 + i]).hex() + y[4:]])
    return frames


def run(mode, flags):
    key = flags.replace(",", "-") or "direct"
    if renamed:
        key = "alternate"
    print(a, key, flush=True)
    file = out / (key + ".json")
    if file.exists() and "--resume" in sys.argv:
        return
    build(flags)
    src = lab / a / target / "release/station"
    d = P("target") / ("river-" + a + "-" + key)
    d.mkdir(exist_ok=True)
    image = d / "monitor.elf"
    shutil.copyfile(src, image)
    probe = None
    if a == "arm" and mode in ("event", "direct", "held"):
        meta = obs.at.describe("rust", "monitor", d.name)
        probe = obs.at.Trace(d, meta)
        probe.icount = meta["icount"] = "shift=3,sleep=off"
        probe.startup_delay = 0.02
    log = []
    with (
        board.device(d.name, "monitor", probe=probe) if a == "arm" else obs.pc(image)
    ) as sock:
        sock.settimeout(20)
        for tx, rx in wire(mode, "stats" in flags):
            if tx:
                sock.sendall(bytes.fromhex(tx))
            log.append([tx, board.receive(sock, bytes.fromhex(rx)).hex()])
    with image.open("rb") as f:
        sections = {
            s.name: s.data_size
            for s in board.ELFFile(f).iter_sections()
            if s["sh_flags"] & 2
        }
    if probe:
        shutil.copyfile(probe.snapshot, image.with_suffix(".ram"))
    data = dict(
        mode=mode,
        features=flags,
        sizes=measure(image, a),
        sections=sections,
        sha256=ext.sha(image),
        frames=log,
    )
    if probe:
        raw = probe.path.read_bytes()
        seq = obs.sequence(meta, raw)
        assert seq == [0] + ([] if mode == "event" else [1, 0] * 6), seq
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        data.update(active=obs.ar.replay(meta, raw), switches=seq, meta=meta)
        (out / (key + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
    if a == "ia32":
        data["observations"] = [
            json.loads(l) for l in image.with_suffix(".jsonl").read_text().splitlines()
        ]
    save(file, data)


if renamed:
    run("held", "held,queue,pool")
    assert before == ext.inventory(kit)
    tmp.cleanup()
    sys.exit(0)
for mode in ["held", "direct", "event", "meter", "alarm", "fifo"]:
    for extra in (
        ["", "queue", "pool", "queue,pool"] if mode not in ("alarm", "fifo") else [""]
    ):
        run(mode, ",".join(filter(None, ["" if mode == "direct" else mode, extra])))
run("held", "held,stats")
save(
    out / "negative.json",
    {
        k: build(k, v)
        for k, v in [
            ("bad-switch", "missing peer"),
            ("dma", "Dma"),
            ("held,event", "conflicting execution models"),
        ]
    },
)
assert before == ext.inventory(kit)
