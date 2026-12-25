"""Read-only evidence validation by default. --collect requires completed runs."""

from pathlib import Path
import csv, hashlib, json, re, sys
from run5 import candidates, check, ROOT, board

D = Path("results/native/n5")
ARCH = ("arm", "ia32")


def load(p):
    return json.loads(p.read_bytes())


def save(name, data):
    (D / name).write_text(
        json.dumps(data, sort_keys=True, indent=2) + "\n", newline="\n"
    )


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows(p):
    return list(csv.DictReader(p.read_text().splitlines()))


def table(name, data, collect):
    if collect:
        with (D / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    assert rows(D / name) == [{k: str(v) for k, v in r.items()} for r in data]


def images():
    builds = {}
    records = {}
    traces = {}
    for a in ARCH:
        for p in (ROOT / a).glob("*.build.json"):
            builds[a + "/" + p.name.split(".")[0]] = load(p)
        for key, c, legal in candidates(a):
            if not legal:
                continue
            for mode in ["sdk", "native"]:
                directory = ROOT / (mode + "-" + a)
                r = load(directory / (key + ".json"))
                elf = (directory if mode == "sdk" else ROOT / a) / (key + ".elf")
                assert sha(elf) == r["sha256"]
                if a == "ia32":
                    with elf.open("rb") as stream:
                        ro = board.ELFFile(stream).get_section_by_name(".rodata").data()
                        paths = re.findall(
                            rb"(?:[A-Z]:[\\/]|[.][.]/common)[^\x00]{1,190}?[.]rs", ro
                        )
                        r["path_lengths"] = sorted(map(len, paths))
                t = r.pop("trace")
                if c["role"] == "edge":
                    t = [[x["path"], x["tx"], x["rx"]] for x in t]
                digest = hashlib.sha256(json.dumps(t).encode()).hexdigest()
                traces[digest] = t
                r["trace_id"] = digest
                records[mode + "/" + a + "/" + key] = r
    save("images.json", records)
    save("builds.json", builds)
    save("controls.json", load(ROOT / "controls.json"))
    with (D / "uart.json").open("w", newline="") as f:
        f.write(json.dumps(traces, sort_keys=True, separators=(",", ":")) + "\n")


def previous(clone, file_deltas=None):
    old = clone / "results/paper/r35"
    runs = [
        dict(group=p.stem, **r)
        for p in sorted((old / "regression").glob("*-run.csv"))
        for r in rows(p)
    ]
    table("regression.csv", runs, True)
    tests = {}
    for p in [
        *(old / "miri").glob("*.txt"),
        *old.glob("*-miri.txt"),
        old / "cases/miri.txt",
        Path("target/n5host.log"),
        Path("target/n5miri.log"),
    ]:
        tests[p.name] = [
            s for s in p.read_text().splitlines() if s.startswith(("miri ", "test "))
        ]
    save("host.json", tests)
    prior = {}
    for n in (3, 4):
        base = load(D.parent / f"n{n}" / "images.json")
        for k, r in base.items():
            if n == 3:
                if k.split("-")[0] not in ["pipeline", "monitor", "actuator", "client"]:
                    continue
                p = Path("target/n3") / k
                observed = "frames"
            else:
                if not k.startswith("native/"):
                    continue
                p = Path("target/n4") / k.removeprefix("native/")
                observed = "trace"
            new = load(p.with_suffix(".json"))
            assert sha(p.with_suffix(".elf")) == new["sha256"]
            expected = r["sizes"].copy()
            expected[0] += (file_deltas or {}).get(k, 0)
            assert new[observed] == r[observed] and new["sizes"] == expected, k
            prior[f"N{n}/{k}"] = new["sha256"]
    save("prior.json", prior)


def semantic(c, t, arch, base):
    if c["role"] == "sampler":
        check(None, "sampler", c, arch, base, t)
        return t
    # Recheck the original stack words first. Absolute frame addresses and
    # frame sizes are port-specific. Only compare non-pointer words across builds.
    history = [dict(path=x, tx=y, rx=z, us=0) for x, y, z in t]
    check(None, "edge", c, arch, base, history)
    result = []
    for path, tx, rx in t:
        words = [rx[i : i + 8] for i in range(0, len(rx), 8)]
        if len(words) == 2 and int(words[0][-2:], 16) >= 80:
            words[1] = "origin"
        if len(words) == 8:
            offset = int(c["scheduler"] == "cooperative")
            for i in (1, 2, 5, 6):
                words[i + offset] = "frame"
        result.append((path, tx, words))
    return result


def features(c):
    f = set()
    if c["pool"] == "external":
        f.add("external")
    if c["queue"] == "Shift":
        f.add("shift")
    if c["role"] == "sampler":
        if not c["shared"]:
            f.add("private")
        if c["buffers"] == 1:
            f.add("one-buffer")
        f.update(
            dict(
                Tagged=[],
                OneShot=["one-shot", "single-peer"],
                Draining=["draining", "drain-peer"],
            )[c["protocol"]]
        )
    else:
        if c["clients"] == 1:
            f.add("one-client")
        if c["scheduler"] == "cooperative":
            f.add("cooperative")
    return f


def verify_images(collect):
    data = load(D / "images.json")
    builds = load(D / "builds.json")
    traces = load(D / "uart.json")
    assert len(builds) == 142 and len(data) == 224
    for digest, t in traces.items():
        assert hashlib.sha256(json.dumps(t).encode()).hexdigest() == digest
    canonical = {}
    sizes = []
    for a in ARCH:
        for key, c, legal in candidates(a):
            b = builds[a + "/" + key]
            assert set(b["features"]) == features(c), (key, b)
            if not legal:
                assert (
                    b["exit"] == 101
                    and b["reason"] == "overlapping clients require wire tags"
                )
                continue
            assert b["exit"] == 0
            for mode in ["sdk", "native"]:
                r = data[mode + "/" + a + "/" + key]
                assert (
                    r["config"] == c
                    and r["arch"] == a
                    and r["key"] == key
                    and r["mode"] == mode
                )
                if mode == "native":
                    assert r["sha256"] == b["sha256"]
                else:
                    assert r["facts"]["serialized"] and r["facts"]["tagged"] == (
                        c["protocol"] == "Tagged"
                    )
                t = traces[r["trace_id"]]
                normal = semantic(c, t, a, r["base"])
                assert canonical.setdefault(key, normal) == normal, (mode, a, key)
                f, s, m, u = r["sizes"]
                if a == "arm":
                    assert 0 < m < 2048 and 0 < u < 1024
                sizes.append(
                    dict(
                        path_bytes=sum(r.get("path_lengths", [])),
                        key=key,
                        arch=a,
                        mode=mode,
                        features="+".join(sorted(features(c))),
                        commands=len(t),
                        file=f,
                        static_or_loaded=s,
                        msp=m,
                        task=u,
                        sha256=r["sha256"],
                    )
                )
        for label in (
            "missing-one-shot",
            "missing-draining",
            "wrong-one-shot",
            "wrong-draining",
            "wrong-tag",
            "peers",
            "protocols",
        ):
            b = builds[a + "/sampler-" + label]
            assert b["exit"] == 101 and b["reason"]
    assert len(canonical) == 56
    assert set(traces) == {r["trace_id"] for r in data.values()}
    table("sizes.csv", sizes, collect)
    logs = load(D / "controls.json")
    assert logs["Q"] == logs["T"] == logs["E"] and len(logs["E"]["steps"]) == 15
    assert logs["E"]["checks"] == {
        k + "/" + u: v
        for k in ("00", "01", "10", "11")
        for u, v in dict(
            protocol=117649, fifo=6561, pool=16384, exhaustion=65535, handoff=378
        ).items()
    }
    print("PASS 112 native + 112 SDK, 30 rejected, Q/T/E controls")


def verify_prior():
    reg = rows(D / "regression.csv")
    assert (
        len(reg) == 59
        and len({r["group"] for r in reg}) == 18
        and all(r["exit"] == "0" for r in reg)
    )
    tests = load(D / "host.json")
    for key in ["n5miri.log", "n5host.log"]:
        assert "7 passed; 0 failed" in tests.pop(key)[-1]
    assert (
        sum(
            int(n)
            for v in tests.values()
            for n in re.findall(
                r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;", " ".join(v)
            )
        )
        == 46
    )
    assert all(
        any("case_e" + str(i) + " ... ok" in line for line in tests["miri.txt"])
        for i in range(1, 9)
    )
    prior = load(D / "prior.json")
    assert len(prior) == 188
    for k, v in prior.items():
        if k.startswith("N3/"):
            assert v == load(D.parent / "n3/images.json")[k[3:]]["sha256"], k
    print("PASS 188 previous images, 59 legacy commands, 46+7 Miri")


def manifest(collect):
    files = set()
    for root in [
        "systems/common",
        "systems/sampler",
        "systems/edge",
        "systems/staging",
        "systems/requests",
        "apps/sampler",
        "apps/edge",
        "components/control",
        "src",
        "tools/n5",
        "platforms/arm/board",
        "platforms/ia32",
        str(D),
    ]:
        files.update(
            p
            for p in Path(root).rglob("*")
            if p.is_file()
            and "target" not in p.parts
            and p.name != "manifest.json"
            and p.suffix
            in (".rs", ".toml", ".lock", ".ps1", ".py", ".csv", ".json", ".ld", ".s")
        )
    files.update(
        Path(p)
        for p in (
            "platforms/shared/session.rs",
            "platforms/shared/edge.rs",
            "Cargo.toml",
            "board.ld",
            "results/native/n1/candidates.csv",
            "tools/r31/oracle.rs",
            "tools/r32/tests/cases.rs",
            "sdk/extensions/bitmap.rs",
        )
    )

    def digest(p):
        return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()

    digests = {p.as_posix(): digest(p) for p in files}
    assert digests["systems/staging/src/lib.rs"] == digests["sdk/extensions/bitmap.rs"]
    if collect:
        save("manifest.json", digests)
    assert digests == load(D / "manifest.json")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    collect = len(sys.argv) > 1
    if collect:
        assert len(sys.argv) == 3 and sys.argv[1] == "--collect"
        D.mkdir(exist_ok=True, parents=True)
        images()
        previous(Path(sys.argv[2]))
    verify_images(collect)
    verify_prior()
    manifest(collect)
