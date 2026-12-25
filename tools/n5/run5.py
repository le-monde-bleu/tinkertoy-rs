"""QEMU harness only. Native images are built independently by Cargo."""

from pathlib import Path
import sys, json, hashlib, csv, shutil, tempfile

sys.path[:0] = ["tools/route_a", "sdk", "tools/paper", "tools"]
import compose, edge24, platform20 as board
from interaction16 import exercise
from verify16 import Replay
from compare23 import measure

ROOT = Path("target/n5")
PEER = {"Tagged": "tagged", "OneShot": "single", "Draining": "drain"}


def candidates(arch):
    for r in csv.DictReader(Path("results/native/n1/candidates.csv").open()):
        if r["arch"] == arch and r["role"] in ("sampler", "edge"):
            yield r["role"] + "-" + r["case"], json.loads(r["config"]), r[
                "result"
            ] == "plan"


def legacy(cfg, arch, image):
    with tempfile.TemporaryDirectory(dir="target") as name:
        root = Path(name).resolve()
        app = root / "client"
        compose.create(cfg["role"], app)
        if cfg["pool"] == "external":
            compose.create("pool", root / "external")
            shutil.copyfile("sdk/extensions/bitmap.rs", root / "external/src/lib.rs")
        (app / "system.toml").write_text(
            "".join(f"{k}={json.dumps(v)}\n" for k, v in cfg.items())
        )
        opts = dict(mode="full", peer=PEER[cfg["protocol"]])
        s = compose.checked_plan(app, arch, **opts)
        compose.build(app, image.resolve(), arch, **opts)
        return s["contracts"]["facts"]


def check(sock, role, cfg, arch, sp, trace=None):
    if role == "sampler":
        args = cfg["protocol"], cfg["shared"], cfg["buffers"]
        if sock is not None:
            return exercise(sock, *args)
        replay = Replay(trace)
        assert exercise(replay, *args) == trace and not replay.items
    else:
        history = [] if trace is None else trace
        edge24.drive(
            sock,
            sp,
            1024 if arch == "arm" else 4096,
            cfg["clients"] == 2,
            cfg["scheduler"] == "preempt",
            history,
        )
        return history


def run(arch, mode, force):
    out = ROOT / (mode + "-" + arch)
    out.mkdir(exist_ok=True, parents=True)
    for key, cfg, legal in candidates(arch):
        if not legal:
            continue
        file = out / (key + ".json")
        fw = out / (key + ".elf") if mode == "sdk" else ROOT / arch / (key + ".elf")
        if (
            not force
            and file.exists()
            and fw.exists()
            and json.loads(file.read_bytes())["sha256"]
            == hashlib.sha256(fw.read_bytes()).hexdigest()
        ):
            continue
        print("start", key, flush=True)
        facts = legacy(cfg, arch, fw) if mode == "sdk" else None
        work = Path("target") / ("measure5-" + mode + "-" + arch)
        work.mkdir(exist_ok=True)
        image = work / "monitor.elf"
        shutil.copyfile(fw, image)
        sha = hashlib.sha256(image.read_bytes()).hexdigest()
        if mode == "native":
            assert (
                sha == json.loads(fw.with_suffix(".build.json").read_bytes())["sha256"]
            )
        sp = board.stack(image, arch)
        role = cfg["role"]
        with (
            board.device(work.name, "monitor")
            if arch == "arm"
            else board.pc(role, image)
        ) as sock:
            sock.settimeout(35)
            board.receive(sock, board.message(0, sp))
            log = check(sock, role, cfg, arch, sp)
        check(None, role, cfg, arch, sp, log)
        sizes = measure(image, arch)
        with image.open("rb") as f:
            sections = {
                s.name: s.data_size
                for s in board.ELFFile(f).iter_sections()
                if s.name in [".text", ".rodata", ".bss", ".data", ".stacks"]
            }
        rec = dict(
            key=key,
            arch=arch,
            mode=mode,
            config=cfg,
            facts=facts,
            base=sp,
            trace=log,
            sizes=sizes,
            sha256=sha,
            sections=sections,
        )
        file.write_text(json.dumps(rec) + "\n", newline="\n")
        print("PASS", key, sizes, len(log), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(sys.argv[1], sys.argv[2], "--force" in sys.argv)
