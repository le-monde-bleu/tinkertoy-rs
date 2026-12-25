"""Experiment only: boot native builds and compare against the frozen SDK."""

import sys, re, shutil, tempfile, hashlib, json
from pathlib import Path

sys.path[:0] = ["tools/route_a", "sdk", "tools", "tools/paper"]
import model21 as m
import compose

ROOT = Path("target/n4")


def recipes():
    for line in Path("tools/n4/recipes.txt").read_text().splitlines():
        key, heap, source = line.split("|")
        fields = re.findall(r"\w+", source)
        assert [fields[i] for i in (0, 1, 5, 11, 18)] == [
            "lifecycle",
            "memory",
            "ready",
            "events",
            "task",
        ], fields
        args = dict(
            heap={"": "none", "buddy-heap": "buddy", "alloc": "free_list"}[heap]
        )
        vals = fields[2:5] + fields[6:11] + fields[12:18] + fields[19:]
        names = "allocator alignment align_bytes queue retention levels policy preempt create wake priority self_priority tick quantum properties initializer finalizer exit".split()
        for k, v in zip(names, vals, strict=True):
            args[k] = (
                int(v)
                if v.isdigit()
                else json.loads(v) if v in ("true", "false") else v.lower()
            )
        cfg = m.config(args)
        m.validate(cfg)
        if key in m.CASES:
            assert cfg == m.config(m.CASES[key]), key
        yield key, cfg


def boot(arch, key, mode, cfg, image):
    work = Path("target") / ("n4-" + mode + "-" + arch)
    work.mkdir(exist_ok=True)
    f = work / "lifecycle.elf"
    shutil.copyfile(image, f)
    expected = m.oracle(cfg["scheduler"])
    with (
        m.device(work.name, "lifecycle") if arch == "arm" else m.pc("lifecycle", f)
    ) as sock:
        sock.settimeout(30)
        trace = m.receive(sock, expected.encode()).decode()
    assert trace == expected
    size = m.sizes(f, arch)
    rec = dict(
        case=key,
        mode=mode,
        arch=arch,
        config=cfg,
        trace=trace,
        sizes=size,
        sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
    )
    print(key, arch, mode, size, trace[:5], flush=True)
    image.with_suffix(".json").write_text(
        json.dumps(rec, indent=2) + "\n", newline="\n"
    )


def run(arch, mode, pattern):
    for key, cfg in recipes():
        if not re.fullmatch(pattern, key):
            continue
        if mode == "native":
            image = ROOT / arch / (key + ".elf")
        else:
            if mode == "full" and not re.fullmatch(
                "(lazy|linked)-(free_list|buddy)(-kill)?", key
            ):
                continue
            if mode == "base" and key not in m.CASES:
                continue
            image = ROOT / (mode + "-" + arch) / (key + ".elf")
            image.parent.mkdir(exist_ok=True, parents=True)
            with tempfile.TemporaryDirectory(dir="target") as tmp:
                app = Path(tmp) / "client"
                compose.create("lifecycle", app)
                (app / "system.toml").write_text(m.manifest(cfg))
                opts = dict(mode="full") if mode == "full" else {}
                if opts:
                    plan = compose.checked_plan(app, arch, **opts)
                    assert set(plan["contracts"]["guards"]) == {"ready", "book"}, plan[
                        "contracts"
                    ]
                compose.build(app, image.resolve(), arch, **opts)
        boot(arch, key, mode, cfg, image)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(*sys.argv[1:])
