"""Audit the N8 denominator and source/toolchain binding without executing Cargo."""

from receive import *
import csv, subprocess


def live(data):
    return [
        l.strip()
        for l in data.decode().splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]


def metrics(data):
    lines = live(data)
    return {
        k: sum(bool(re.search(p, l)) for l in lines)
        for k, p in dict(
            lines=".",
            traits=r"\bpub\s+(?:unsafe\s+)?trait\s",
            macros="macro_rules!",
            unsafe=r"\bunsafe\b",
            asm=r"\b(?:global_)?asm!",
            cfg=r"^#\[cfg\(",
            functions=r"^pub fn ",
        ).items()
    }


def scope(root, read, version):
    inputs = (
        read("host/contract-check/open.rs")
        .decode()
        .split('const INPUTS: &str = "')[1]
        .split('"')[0]
        .split()
    )
    files = sorted(
        k for k in root if any(k == i or k.startswith(i + "/") for i in inputs)
    )
    lines = []
    for k in files:
        raw = read(k)
        try:
            raw.decode()
        except UnicodeDecodeError:
            pass
        else:
            raw = raw.replace(b"\r\n", b"\n")
        lines.append(f"{digest(raw)} {k}\n")
    body = "".join(lines).encode()
    return dict(files=len(files), inputs=digest(body), scope=digest(version + body))


def audit():
    rows = list(csv.DictReader((out.parent / "n9/scope.csv").open()))
    frozen = {r["file"]: r["scope"] for r in rows if r["budget"] == "1"}
    tabs = {}
    versions = {}
    for phase in ("n8", "open"):
        with tarfile.open(base / (phase + ".tar")) as tar:
            names = {m.name for m in tar if m.isfile()}
            read = lambda k: tar.extractfile(k).read()
            if phase == "n8":
                original = names
                for r in rows:
                    if r["file"] in frozen:
                        assert digest(read(r["file"])) == r["sha256"]
            else:
                for k in names - original:
                    if (
                        k.endswith((".rs", ".s"))
                        and k.startswith(
                            (
                                "assembly/",
                                "components/",
                                "platforms/",
                                "host/",
                                "src/",
                                "systems/",
                            )
                        )
                        and "/tests/" not in k
                    ):
                        frozen[k] = (
                            "build"
                            if k in ("assembly/link.rs", "host/contract-check/open.rs")
                            else "runtime"
                        )
                linux = (
                    (base / "transfer/open/result/arm/env.txt")
                    .read_bytes()
                    .split(b"cargo 1.82")[0]
                )
                windows = subprocess.check_output(["rustc", "-Vv"])
                for os, version in [("linux", linux), ("windows", windows)]:
                    versions[os] = dict(
                        version=version.decode(), **scope(names, read, version)
                    )
                assert versions["windows"]["inputs"] == versions["linux"]["inputs"]
                for arch in ("arm", "ia32"):
                    for row in (
                        (base / f"transfer/open/result/{arch}/decisions")
                        .read_text()
                        .splitlines()
                    ):
                        assert row.split()[2] == versions["linux"]["scope"]
                    review = json.loads(
                        (out.parent / f"n14/{arch}-review.json").read_bytes()
                    )
                    assert review["report"].split()[2] == versions["windows"]["scope"]
            details = {k: metrics(read(k)) for k in sorted(frozen)}
            sums = {
                k: sum(row[k] for row in details.values())
                for k in next(iter(details.values()))
            }
            sums.update(
                runtime=sum(
                    v["lines"]
                    for k, v in details.items()
                    if frozen[k] not in ("build", "checker")
                ),
                scripts=sum(v == "build" for v in frozen.values()),
                assembly=sum(
                    v["lines"] for k, v in details.items() if k.endswith((".s", ".S"))
                ),
            )
            tabs[phase] = dict(totals=sums, files=details)
    assert tabs["n8"]["totals"]["lines"] == 9476
    for k, v in json.loads((out.parent / "n14/budget.json").read_bytes())[
        "totals"
    ].items():
        assert tabs["open"]["totals"][k] == v, (k, v, tabs["open"]["totals"])
    tabs["versions"] = versions
    tabs["envelope"] = (
        tabs["open"]["totals"]["lines"]
        + len(live(P("examples/n15/link.rs").read_bytes()))
        + 6
    )
    assert tabs["envelope"] <= 10423
    return tabs


def symbols():
    import sys

    sys.path.insert(0, "tools/n10")
    from boot import board

    stats = {}
    for a in ("arm", "ia32"):
        for phase in ("client", "n8", "open", "compat"):
            for f in sorted((base / f"transfer/{phase}/result/{a}").glob("*.elf")):
                with f.open("rb") as stream:
                    e = board.ELFFile(stream)
                    names = [
                        s.name for s in e.get_section_by_name(".symtab").iter_symbols()
                    ]
                    paths = []
                    if a == "ia32":
                        ro = e.get_section_by_name(".rodata").data()
                        paths = [
                            x.decode()
                            for x in re.findall(
                                rb"(?:\.\./|/src/|src/)[\w./-]+\.rs", ro
                            )
                        ]
                    stats[f"{phase}/{a}/{f.stem}"] = dict(
                        sha=digest(f.read_bytes()),
                        paths=paths,
                        worker=any("4port6worker" in n for n in names),
                        water=any("station_logic5water" in n for n in names),
                        heap=sorted(
                            n
                            for n in names
                            if n.startswith(
                                ("__rust_alloc", "__rust_realloc", "__rust_dealloc")
                            )
                        ),
                    )
    return stats


if __name__ == "__main__":
    assert __debug__
    for name, obj in [("scope", audit()), ("symbols", symbols())]:
        (out / (name + ".json")).write_text(
            json.dumps(obj, sort_keys=True, indent=2) + "\n", newline="\n"
        )
        if name == "scope":
            print(obj["n8"]["totals"], obj["open"]["totals"])
