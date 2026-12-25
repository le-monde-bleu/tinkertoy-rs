"""N4 archive. --collect takes a completed R36 regression checkout."""

import csv, hashlib, json, re, sys, tempfile
from pathlib import Path
from replay import recipes, compose, m, ROOT

D = Path("results/native/n4")
ARCH = ("arm", "ia32")


def read(f):
    return json.loads(f.read_bytes())


def write(f, data):
    f.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", newline="\n")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def table(path, rows, collect):
    if collect:
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    assert list(csv.DictReader(path.read_text().splitlines())) == [
        {k: str(v) for k, v in row.items()} for row in rows
    ]


def coverage():
    out = {}
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        app = Path(tmp) / "client"
        compose.create("lifecycle", app)
        for key, cfg in recipes():
            (app / "system.toml").write_text(m.manifest(cfg))
            for arch in ARCH:
                try:
                    c = compose.checked_plan(app, arch, mode="full")["contracts"]
                except ValueError as err:
                    data = dict(scope="ordinary", reason=str(err))
                else:
                    assert sorted(c["guards"]) == ["book", "ready"]
                    data = dict(scope="full", observed_pair=c["facts"]["observed_pair"])
                assert out.setdefault(key, data) == data
    return out


def record(clone):
    D.mkdir(parents=True, exist_ok=True)
    write(D / "scope.json", coverage())
    raw = {}
    for arch in ARCH:
        for mode in ["base", "full", "native"]:
            root = ROOT / (arch if mode == "native" else mode + "-" + arch)
            for elf in sorted(root.glob("*.elf")):
                info = read(elf.with_suffix(".json"))
                assert digest(elf) == info["sha256"]
                with elf.open("rb") as stream:
                    info["sections"] = {
                        s.name: s.data_size
                        for s in m.ELFFile(stream).iter_sections()
                        if s.name in [".text", ".rodata", ".bss", ".data", ".stacks"]
                    }
                raw[mode + "/" + arch + "/" + elf.stem] = info
    write(D / "images.json", raw)
    write(D / "frames.json", read(ROOT / "frames.json"))
    write(D / "rejections.json", {a: read(ROOT / a / "rejections.json") for a in ARCH})
    old = clone / "results/paper/r35"
    reg = [
        dict(group=p.stem, **r)
        for p in sorted((old / "regression").glob("*-run.csv"))
        for r in csv.DictReader(p.read_text().splitlines())
    ]
    table(D / "regression.csv", reg, True)
    tests = {}
    for path in [
        *(old / "miri").glob("*.txt"),
        *old.glob("*-miri.txt"),
        old / "cases/miri.txt",
        *Path("target").glob("n4-*-*.log"),
    ]:
        if path.suffix == ".log" and not re.fullmatch(
            r"n4-(host|miri)-(kill|terminate).log", path.name
        ):
            continue
        tests[path.name] = [
            s
            for s in path.read_text().splitlines()
            if s.startswith(("miri ", "test ", "instance="))
        ]
    write(D / "host.json", tests)
    prev = {}
    for k in read(D.parent / "n3/images.json"):
        if k.split("-")[0] in ["pipeline", "actuator", "monitor", "client"]:
            p = Path("target/n3") / k
            r = read(p.with_suffix(".json"))
            assert digest(p.with_suffix(".elf")) == r["sha256"]
            prev[k] = {x: r[x] for x in ["sha256", "sizes", "frames"]}
    write(D / "previous.json", prev)


def verify(collect):
    # Pin the actual image sources, test fixtures and captured records. Normalize Git line endings.
    roots = [
        "systems/lifecycle",
        "tools/n4",
        "systems/common",
        "components/resource-guards",
        "src",
        "apps/lifecycle",
    ]
    files = {
        Path(x)
        for x in [
            "Cargo.toml",
            "board.ld",
            "platforms/arm/board/machine.rs",
            "platforms/arm/board/switch.s",
            "platforms/ia32/boot.s",
            "platforms/ia32/pc.rs",
            "platforms/ia32/machine.rs",
            "platforms/ia32/link.ld",
            "platforms/shared/arena.rs",
            "platforms/shared/buddy.rs",
        ]
    }
    for root in roots:
        files.update(
            p
            for p in Path(root).rglob("*")
            if p.is_file()
            and "target" not in p.parts
            and p.suffix in {".rs", ".lock", ".toml", ".ps1", ".py", ".txt"}
        )
    configs = dict(recipes())
    assert len({json.dumps(c, sort_keys=True) for c in configs.values()}) == 52
    assert len(configs) == 56 and set(m.CASES) <= configs.keys()
    scope = read(D / "scope.json")
    pairs = {
        q + "-" + b + x
        for q in ["linked", "lazy"]
        for b in ["free_list", "buddy"]
        for x in ["", "-kill"]
    }
    assert set(scope) == set(configs) and pairs <= {
        k for k, v in scope.items() if v["scope"] == "full"
    }
    assert sum(scope[k]["observed_pair"] for k in pairs) == 4
    for section, fields in m.SCHEMA["lifecycle"].items():
        for field, choices in fields.items():
            assert {c[section][field] for c in configs.values()} == set(choices), (
                section,
                field,
            )
    assert (
        len(
            {
                (v["scheduler"]["queue"], v["memory"]["allocator"])
                for v in configs.values()
            }
        )
        == 24
    )
    raw = read(D / "images.json")
    sizes = []
    expected = {
        mode + "/" + a + "/" + k
        for a in ARCH
        for mode, keys in [("base", m.CASES), ("full", pairs), ("native", configs)]
        for k in keys
    }
    assert set(raw) == expected
    for name, r in sorted(raw.items()):
        mode, a, k = name.split("/")
        assert (r["mode"], r["arch"], r["case"]) == (mode, a, k)
        assert r["config"] == configs[k]
        assert r["trace"] == m.oracle(configs[k]["scheduler"])
        f, ram, main, task = r["sizes"]
        if a == "arm":
            assert 0 < main < 2048 and 0 < task < 1024
        else:
            assert main == task == ""
        sizes.append(
            dict(
                mode=mode,
                arch=a,
                case=k,
                scope=scope[k]["scope"],
                file=f,
                static_or_loaded=ram,
                msp=main,
                task=task,
                sha256=r["sha256"],
            )
        )
    table(D / "sizes.csv", sizes, collect)
    frames = read(D / "frames.json")
    assert {(v["arch"], v["case"]) for v in frames} == {
        (a, k) for a in ARCH for k in pairs
    }
    for v in frames:
        assert v["sha256"] == raw["native/" + v["arch"] + "/" + v["case"]]["sha256"]
        kill = v["case"].endswith("-kill")
        lo, hi = (int(x, 16) for x in v["child_stack"])
        assert [r["instance"] for r in v["events"]] == list(range(1, 7))
        for r in v["events"]:
            assert [step[0] for step in r["release"]] == ["free", "returned"]
            assert not lo <= int(r["release"][0][2], 16) < hi
            assert r["last_child_reply"] == (10 if kill else 15)
            assert r["exit_replies"] == ([["parent", 0]] if kill else [])
    bad = read(D / "rejections.json")
    assert (
        bad["arm"] == bad["ia32"]
        and len({r["case"] for r in bad["arm"]}) == 11
        and all(r["exit"] == 101 for r in bad["arm"])
    )
    tests = read(D / "host.json")
    for mode in ["host", "miri"]:
        for how in ["terminate", "kill"]:
            lines = tests.pop(f"n4-{mode}-{how}.log")
            assert "4 passed; 0 failed" in lines[-1]
            instances = [s.split("instance=")[1] for s in lines if "instance=" in s]
            assert [int(s.split()[0]) for s in instances] == list(range(1, 7))
            for s in instances:
                assert s.count("released:1") == 1 and s.endswith(
                    "trap:1/2 released:1"
                    if how == "terminate"
                    else "trap:0/2 released:1 reply:0/2"
                )
    assert (
        sum(
            int(n)
            for lines in tests.values()
            for n in re.findall(
                r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;", " ".join(lines)
            )
        )
        == 46
    )
    commands = list(csv.DictReader((D / "regression.csv").read_text().splitlines()))
    assert (
        len(commands) == 59
        and len({r["group"] for r in commands}) == 18
        and all(r["exit"] == "0" for r in commands)
    )
    previous = read(D / "previous.json")
    assert len(previous) == 76
    n3 = read(D.parent / "n3/images.json")
    for k, r in previous.items():
        assert r["frames"] == n3[k]["frames"] and r["sizes"] == n3[k]["sizes"], k
    files.update(
        p
        for p in D.iterdir()
        if p.is_file() and p.name != "manifest.json" and p.suffix in {".json", ".csv"}
    )
    hashes = {
        p.as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in files
    }
    if collect:
        write(D / "manifest.json", hashes)
    assert hashes == read(D / "manifest.json"), "N4 inputs or results changed"
    print(
        "PASS 56 recipes x 2, 46 SDK controls, 22 rejections, 76 previous images, 59 legacy commands, 46+8 Miri"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    collect = len(sys.argv) > 1
    if collect:
        assert len(sys.argv) == 3 and sys.argv[1] == "--collect"
        record(Path(sys.argv[2]))
    verify(collect)
