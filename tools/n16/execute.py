"""Detached receiver. Requires only the transferred ELF set and the audited receipts."""

import gzip, json, shutil, sys
from receive import P, base, out, roles, digest

sys.path[:0] = ["tools/n12", "tools/n10", "tools/n5"]
import run5, observe as obs
from boot import measure, board, sha

assert __debug__
a = sys.argv[1]
ref = out.parent / "n15"


def read(p):
    return json.loads(p.read_bytes())


def send(s, tx, rx):
    if tx:
        s.sendall(bytes.fromhex(tx))
    assert board.receive(s, bytes.fromhex(rx)).hex() == rx


def exercise(s, phase, key, img):
    if phase == "client":
        frames = read(ref / f"external-{a}" / (key.replace(",", "-") + ".json"))[
            "frames"
        ]
    elif key.startswith("contract-"):
        frames = obs.history(obs.levels, False)
    else:
        case = read(ref / "defaults.json")[a + "/" + key]["case"]
        frames = read(ref / a / f"{key}-{case}.json")["frames"]
        if key == "lifecycle":
            board.receive(s, frames.encode())
            return frames
        if key in ("sampler", "edge"):
            sp = board.stack(img, a)
            board.receive(s, board.message(0, sp))
            config = json.loads(P("results/native/n5/images.json").read_bytes())[
                f"native/{a}/{key}-{case}"
            ]["config"]
            log = run5.check(s, key, config, a, sp)
            run5.check(None, key, config, a, sp, log)
            return log
        if key != "gateway" and (key != "pipeline" or a == "arm"):
            frames[0] = [
                "",
                board.message(
                    {"actuator": 1, "thermal": 15}.get(key, 0), board.stack(img, a)
                ).hex(),
            ]
    for tx, rx in frames:
        send(s, tx, rx)
    return frames


def run(phase, key, h):
    name = f"{phase}-{a}-{key}"
    folder = out / "machine"
    folder.mkdir(exist_ok=True)
    src = base / "transfer" / phase / "result" / a / (key + ".elf")
    assert sha(src) == h
    result = folder / (name + ".json")
    if "--resume" in sys.argv and result.exists() and read(result)["sha"] == h:
        return
    print(name, flush=True)
    d = P("target") / ("cold16-" + name.replace(",", "-"))
    d.mkdir(exist_ok=True)
    role = key if key in ("lifecycle", "gateway") else "monitor"
    f = d / (role + ".elf")
    shutil.copyfile(src, f)
    assert sha(f) == h
    with f.open("rb") as stream:
        e = board.ELFFile(stream)
        sections = {s.name: s.data_size for s in e.iter_sections() if s["sh_flags"] & 2}
        loads = [
            [s["p_vaddr"], s["p_filesz"], s["p_memsz"]]
            for s in e.iter_segments()
            if s["p_type"] == "PT_LOAD"
        ]
    probe = None
    if a == "arm" and not key.startswith(("meter", "alarm", "fifo")):
        meta = obs.at.describe("rust", role, d.name)
        meta["role"] = key
        probe = obs.at.Trace(d, meta)
        if role == "monitor":
            probe.icount = meta["icount"] = "shift=3,sleep=off"
        probe.startup_delay = 0.35 if role == "gateway" else 0.08
    port = key if key in roles else "pipeline"
    with (
        board.device(d.name, role, probe=probe) if a == "arm" else board.pc(port, f)
    ) as s:
        s.settimeout(40)
        frames = exercise(s, phase, key, f)
    rec = dict(sha=h, frames=frames, loads=loads, sections=sections)
    if key in ("edge", "sampler"):
        rec["base"] = board.stack(f, a)
    if probe:
        shutil.copyfile(probe.snapshot, f.with_suffix(".ram"))
        raw = probe.path.read_bytes()
        meta.update(
            records=len(raw) // 32, instructions=int.from_bytes(raw[-8:], "little")
        )
        rec.update(meta=meta, active=obs.ar.replay(meta, raw))
        (folder / (name + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
    rec["sizes"] = measure(f, a)
    assert sha(f) == h
    result.write_text(json.dumps(rec, indent=2) + "\n", newline="\n")


for phase in ("n8", "open", "client") + (("compat",) if a == "ia32" else ()):
    for key, row in read(out / "handoff.json")[phase + "/" + a]["images"].items():
        if not key.endswith("-repeat"):
            run(phase, key, row["sha"])
