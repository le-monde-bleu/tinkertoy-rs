"""Rebuild SDK combinations and replay independently predicted trap orders."""

import csv, hashlib, json, subprocess as sp, sys, shutil, tempfile, tomllib
from pathlib import Path
from stage import R21
from platform20 import pc, device, report, receive, ELFFile
from catalog import plan, SCHEMA
from component_model import validate, verify, components
from copy import deepcopy

OUT = R21 / "model"
APP = Path("apps/lifecycle")
BASE = tomllib.loads((APP / "system.toml").read_text())
CASES = {
    "default": {},
    "heap": dict(queue="sparse", heap="free_list"),
    "bitmap_heap": dict(queue="sparse", heap="bitmap"),
    "buddy_heap": dict(queue="sparse", heap="buddy"),
    "retain": dict(queue="sparse", heap="buddy", retention="retain"),
    "linked": dict(queue="linked"),
    "buddy": dict(allocator="buddy"),
    "feedback": dict(policy="feedback", levels=2),
    "static": dict(levels=2),
    "fixed": dict(
        allocator="fixed",
        alignment="exact",
        align_bytes=0,
        queue="fifo",
        levels=1,
        properties="none",
        tick="ignore",
        quantum=0,
        create="keep",
        wake="keep",
        preempt=False,
        initializer="frame",
        finalizer="drop",
        exit="kill",
    ),
    "fast": dict(
        allocator="fast",
        alignment="power_of_two",
        align_bytes=0,
        properties="id",
        levels=3,
        create="standard",
        wake="standard",
        priority="standard",
        self_priority="standard",
        tick="standard",
        quantum=3,
    ),
    "bounded": dict(
        allocator="bounded",
        queue="linked",
        tick="rotate",
        quantum=0,
        properties="level",
        exit="kill",
        create="keep",
    ),
    "bounded_fast": dict(
        allocator="bounded_fast",
        queue="fifo",
        levels=1,
        properties="fields",
        tick="countdown",
        quantum=1,
        exit="kill",
    ),
    "wide": dict(
        properties="wide",
        preempt=False,
        create="standard",
        wake="standard",
        tick="standard",
    ),
    "state": dict(
        properties="state", create="keep", wake="keep", tick="ignore", quantum=0
    ),
    "attributes": dict(
        properties="attributes", create="keep", wake="balance", quantum=16
    ),
}


def config(params):
    c = deepcopy(BASE)
    for k, v in params.items():
        (section,) = [c[s] for s in SCHEMA["lifecycle"] if k in c[s]]
        section[k] = v
    return c


def manifest(c):
    return 'role = "lifecycle"\n' + "".join(
        f"\n[{s}]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in c[s].items())
        for s in SCHEMA["lifecycle"]
    )


def negative():
    errors = {}
    for params in [
        dict(levels=True),
        dict(queue="fifo"),
        dict(queue="sparse"),
        dict(heap="buddy"),
        dict(retention="retain"),
        dict(alignment="exact"),
        dict(align_bytes=3),
        dict(quantum=0),
        dict(tick="rotate"),
        dict(levels=1, policy="feedback"),
        dict(policy="feedback", tick="ignore", quantum=0),
        dict(properties="unknown"),
        dict(allocator="Fixed<42>"),
        dict(exit="none"),
        dict(quantum=17),
        dict(preempt=1),
    ]:
        try:
            validate(config(params))
        except ValueError as exc:
            errors[json.dumps(params)] = str(exc)
        else:
            raise AssertionError(params)
    for reason, key, value in [
        ("missing", "requires", ["unknown"]),
        ("cycle", "requires", ["application"]),
        ("ownership", "state", ["frames"]),
        ("provider", "provides", "machine"),
    ]:
        nodes = components(BASE, "arm")
        nodes[-1][key] = value
        try:
            verify(nodes)
        except ValueError as exc:
            errors[reason] = str(exc)
        else:
            raise AssertionError(reason)
    return errors


def oracle(s):
    high = s["levels"] > 1
    immediate = high and (
        s["create"] == "higher" or s["create"] == "standard" and s["preempt"]
    )
    prefix = "SCT" if immediate else ("CTS" if s["tick"] == "ignore" else "CST")
    woke = s["wake"] == "balance" or s["wake"] == "standard" and s["preempt"]
    # Parent and child have equal rank at Wake. Child restores rank before ticking.
    expire = s["tick"] != "ignore" and (
        not high or s["levels"] == 2 and s["policy"] == "feedback"
    )
    return (prefix + ("*W" if woke and not expire else "W*")) * 6 + "PASS\n"


def run(src, image, arch, dest, expected):
    sp.run(
        [
            sys.executable,
            "sdk/compose.py",
            "build",
            src,
            "--platform",
            arch,
            "-o",
            image,
        ],
        check=True,
    )
    with (
        pc("lifecycle", image)
        if arch == "ia32"
        else device(image.parent.name, "lifecycle")
    ) as sock:
        log = receive(sock, expected.encode())
    dest.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(image, dest / image.name)
    if arch == "arm":
        shutil.copyfile(image.with_suffix(".ram"), dest / "lifecycle.ram")
    shutil.copyfile(src / "system.toml", dest / "system.toml")
    (dest / "trace.json").write_text(json.dumps(log.decode()) + "\n")


def sizes(image, arch):
    if arch == "arm":
        m = report(image)
        # R40 maps child 1 to physical slot 2 in the kill profile.
        kill = tomllib.loads(image.with_name("system.toml").read_text())["lifecycle"]["exit"] == "kill"
        used = {0, 2 if kill else 1}
        assert 0 < m["kernel"] < 2048
        assert all(0 < m["users"][i] < 1024 for i in used)
        assert all(n == 0 for i, n in enumerate(m["users"]) if i not in used)
        return [m["flash"], m["static_ram"], m["kernel"], max(m["users"])]
    with image.open("rb") as f:
        loads = [s for s in ELFFile(f).iter_segments() if s["p_type"] == "PT_LOAD"]
        return [sum(s[k] for s in loads) for k in ("p_filesz", "p_memsz")] + ["", ""]


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    check = "--check" in sys.argv
    OUT.mkdir(exist_ok=True, parents=True)
    errors = json.dumps(negative(), indent=2) + "\n"
    if not check:
        (OUT / "negative.json").write_text(errors)
    assert errors == (OUT / "negative.json").read_text()
    rows = []
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        src = Path(tmp) / "custom"
        sp.run([sys.executable, "sdk/compose.py", "new", "lifecycle", src], check=True)
        for name, params in CASES.items():
            c = config(params)
            (src / "system.toml").write_text(manifest(c))
            expected = oracle(c["scheduler"])
            for arch in ["arm", "ia32"]:
                spec = plan(src, arch)
                assert spec["config"] == c
                dest = OUT / name / arch
                image = dest / "lifecycle.elf"
                if not check and (
                    "--resume" not in sys.argv or not (dest / "trace.json").exists()
                ):
                    print(name, arch, expected.strip(), flush=True)
                    run(src, Path("target/sdk21/lifecycle.elf"), arch, dest, expected)
                assert tomllib.loads((dest / "system.toml").read_text()) == c
                assert json.loads((dest / "trace.json").read_text()) == expected
                rows.append(
                    [
                        name,
                        arch,
                        expected[:5],
                        *sizes(image, arch),
                        hashlib.sha256(image.read_bytes()).hexdigest(),
                        hashlib.sha256(spec["assembly"].encode()).hexdigest(),
                    ]
                )
    path = OUT / "summary.csv"
    if not check:
        with path.open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(
                "case,arch,cycle,flash_or_filesz,static_ram_or_memsz,msp,psp,sha256,assembly_sha256".split(
                    ","
                )
            )
            w.writerows(rows)
    assert list(csv.reader(path.read_text().splitlines()))[1:] == [
        list(map(str, row)) for row in rows
    ]
    print("verified", len(rows), "images", len(negative()), "rejections")


if __name__ == "__main__":
    main()
