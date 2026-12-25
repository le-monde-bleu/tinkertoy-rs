"""Import detached runs and check handoff boundaries. Run from repository root."""

from replay import *
import subprocess as sp, re, zipfile, collections


def table(name, rows):
    with (D / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def regression():
    assert (
        sp.check_output(["git", "rev-parse", "HEAD"], cwd=A, text=True).strip()
        == "6ab3f0e4372546619b2c816e57063401ff15431b"
    )
    assert (
        sp.check_output(["git", "rev-parse", "HEAD"], cwd=C, text=True).strip()
        == "aabe95b8c3c3ef2275eac5959347cd41fd4def3c"
    )
    exits = {}
    for p in [A, C]:
        exits[p.name] = {
            f.stem: int(f.read_text()) for f in (p / "target").glob("*.exit")
        }
        assert not any(exits[p.name].values())
    assert (
        set(
            "cpp idle eval cppEnd base arm host plat uart attr last miriAll migration newMiri".split()
        )
        <= exits[A.name].keys()
    )
    save(D / "exits.json", exits)
    for alias, name in zip(
        "arm0 base0 host0 plat0 attribution delivery miri0 miri1 miri2".split(),
        "arm base host plat attr last miriAll migration newMiri".split(),
    ):
        shutil.copyfile(
            A / "target" / (name + ".exit"), A / "target" / (alias + ".exit")
        )
    for args in [
        [str(P("tools/n8/detached.py").resolve())],
        ["tools/n7/verify.py", "--collect", (C / "target/n7/dir").read_text().strip()],
        ["tools/n7/verify.py"],
    ]:
        sp.run([sys.executable, "-B", *args], cwd=C, check=True)
    for stage in ["n6", "n7"]:
        root = C / "results/native" / stage
        folder = D / stage
        folder.mkdir(exist_ok=True)
        for f in root.iterdir():
            if f.is_file():
                shutil.copyfile(f, folder / f.name)
    n = D / "n6"
    rows = list(csv.DictReader((n / "regression.csv").open()))
    assert len(rows) == 59 and len(set(x["group"] for x in rows)) == 18
    for x in rows:
        assert x["exit"] == "0"
        x["path"] = "A R36 only"
        x["related_native_evidence_not_equivalent"] = {
            "platforms-run": "B default both",
            "uart-run": "B sampler and edge",
            "sdk-run": "C n7 downstream",
            "model-run": "C n6 decisions",
            "extension-run": "C n7 meter",
            "modules-run": "C n6 prior",
            "host-run": "C n6 checks",
            "images-run": "B proof and checked",
            "arm-run": "B ARM default",
            "repeat-run": "B paired edge",
            "routes-run": "B lifecycle and edge",
            "attribution-run": "B active",
        }.get(x["group"], "-")
    table("regression-map.csv", rows)
    tests = []
    for source, file in [
        ("A", n / "host.json"),
        ("C", n / "checks.json"),
        ("C", D / "n7/checks.json"),
    ]:
        for key, lines in load(file).items():
            if key == "n5host.log" or source == "C" and "miri" not in key:
                continue
            for l in lines:
                if l.startswith("test ") and (
                    l.endswith(" ... ok") or " ... depth=" in l
                ):
                    route = "C" if key == "n5miri.log" else source
                    tests.append(
                        dict(
                            environment=route,
                            suite=key,
                            test=l[5:].split(" ...")[0],
                            result="ok",
                        )
                    )
    table("miri-map.csv", tests)
    print(collections.Counter(t["environment"] for t in tests))
    assert collections.Counter(t["environment"] for t in tests) == {"A": 46, "C": 22}


def isolation():
    trees = []
    with zipfile.ZipFile(D / "isolation.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(B.rglob("*")):
            if not f.is_file() or f.suffix == ".elf":
                continue
            rel = f.relative_to(B).as_posix()
            z.write(f, rel)
            if f.suffix == ".tree":
                s = f.read_text()
                names = sorted(set(re.findall(r'execve\("([^"]+)"', s)))
                assert names and "AF_INET" not in s and "execveat(" not in s
                assert all(
                    P(v).name
                    in "build-script-build build-script-checked build-script-role-build cargo cc collect2 contract-check ld rust-lld rustc".split()
                    for v in names
                )
                if "/" in rel:
                    assert '"build", "--release", "--frozen"' in s
                trees.append(dict(log=rel, executables=" ".join(names), sha256=sha(f)))
            elif rel.endswith("-env.txt"):
                s = f.read_text()
                assert "CARGO_NET_OFFLINE=true" in s and re.findall(
                    r"^\s*(\w+):\s+\d+", s.split("Inter-|")[-1], re.M
                ) == ["lo"]
    assert len(trees) == 48
    table("processes.csv", trees)
    for name in ["source.sha", "compiler.sha"]:
        f = B / "arm" / name
        assert sha(f) == sha(B / "ia32" / name)
        if name == "source.sha":
            files = {
                p[2:]: h
                for h, p in (l.split("  ", 1) for l in f.read_text().splitlines())
            }
            assert set(files) == set(P("target/n8/inputs.txt").read_text().splitlines())
            for p, h in files.items():
                assert (
                    sha(P(p)) == h
                    and P(p).suffix not in (".py", ".elf", ".pyc")
                    and not p.startswith(("target/", "sdk/"))
                ), p
    assert (D / "linux.tsv").read_text().splitlines()[0] == (
        B / "scope"
    ).read_text().strip()
    for t, pair, h, digest in [
        l.split("\t") for l in (D / "linux.tsv").read_text().splitlines()[1:]
    ]:
        a = "arm" if t.startswith("thumb") else "ia32"
        proof = D / f"{a}-{pair}.json"
        assert (
            sha(proof) == digest
            and load(proof)["sha256"] == h
            and load(proof)["trace"] == "SCT*W" * 6 + "PASS\n"
        )
    for a in ["arm", "ia32"]:
        ids = set()
        for phase in ["proof", "default", "checked"]:
            for k, r in load(D / f"{phase}-{a}.json").items():
                f = B / a / (k + ".elf")
                assert (
                    sha(f)
                    == r["sha256"]
                    == f.with_suffix(".sha").read_text().split()[0]
                )
                ids.add(k)
        assert len(ids) == 22 and ids | {"edge-warm"} == {
            p.stem for p in (B / a).glob("*.elf")
        }
        assert sha(B / a / "edge.elf") == sha(B / a / "edge-warm.elf")
    print(len(files), "inputs", len(trees), "trees, 44 boots")


if __name__ == "__main__":
    if "isolation" in sys.argv:
        isolation()
    if "regression" in sys.argv:
        regression()
