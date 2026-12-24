"""Read back R38 results against the R36 after-images frozen by R37."""

from audit38 import OUT, read, table, inventory
from pathlib import Path
import sys, hashlib, json, re

W = Path("target/r38")
sys.path.insert(0, str(W / ".emu"))
from elftools.elf.elffile import ELFFile

A = Path("results/paper/r36/rebuild")
B = W / "results/paper/r35"


def archive():
    rows = []
    for old in sorted((A / "regression").glob("*-run.csv")):
        current = read(B / "regression" / old.name)
        assert current == read(old) and all(r["exit"] == "0" for r in current), old
        rows.extend(
            [[old.name[:-8], i + 1, r["command"], 0] for i, r in enumerate(current)]
        )
    assert len(rows) == 59 and len({r[0] for r in rows}) == 18
    table("commands.csv", "group step command exit", rows)
    for item in [
        "images.csv",
        "active.csv",
        "platforms/matrix.csv",
        "pairs18/cost.csv",
    ]:

        def after(base):
            return [
                r
                for r in read(base / "regression" / item)
                if r.get("stage", "after") == "after"
            ]

        left, right = after(A), after(B)
        unchanged = {
            "arch",
            "role",
            "case",
            "queue",
            "version",
            "protocol",
            "stage",
            "frames",
            "accepted",
            "busy",
            "data",
            "cancelled",
            "timeout",
            "lost",
        }
        keys = [k for k in left[0] if k in unchanged]
        measures = [
            k for k in left[0] if k not in unchanged and k not in ["build_us", "sha256"]
        ]
        fields = keys + [x + "_" + k for k in measures for x in ["r37", "r38", "delta"]]
        rows = []
        for x, y in zip(left, right, strict=True):
            assert all(x[k] == y[k] for k in keys)
            row = [x[k] for k in keys]
            for k in measures:
                assert bool(y[k]) == bool(x[k])
                row.extend([x[k], y[k], int(y[k]) - int(x[k]) if x[k] else ""])
            rows.append(row + ([x["sha256"], y["sha256"]] if "sha256" in x else []))
        if "sha256" in x:
            fields += ["r37_sha256", "r38_sha256"]
        table(Path(item).name, " ".join(fields), rows)
    rows = []
    for item in read(B / "regression/platforms/matrix.csv"):
        arch, role = item["arch"], item["case"]
        if arch != "ia32":
            continue

        def sections(base):
            p = base / "regression/platforms" / arch / role / "monitor.elf"
            with p.open("rb") as f:
                e = ELFFile(f)
                return [
                    (
                        e.get_section_by_name(k).data_size
                        if e.get_section_by_name(k) is not None
                        else 0
                    )
                    for k in (".text", ".rodata", ".data", ".bss")
                ] + [e.get_section_by_name(".rodata").data().count(b"tinkertoy-rs-")]

        a, b = sections(A), sections(B)
        rows.append([role, *[j - i for i, j in zip(a[:4], b[:4])], a[4], b[4]])
    table(
        "sections.csv",
        "case text_delta rodata_delta data_delta bss_delta old_paths new_paths",
        rows,
    )
    print("18 groups 59 commands PASS")


def miri():
    dest = OUT / "miri"
    dest.mkdir(exist_ok=True)

    def tests(text):
        return sorted(re.findall(r"^test (\S+) \.\.\. ", text, re.M))

    count = 0
    for n in [
        "miri/suites",
        *[f"miri/{c}" for c in "QTEP"],
        "cases/miri",
        "migration-miri",
        "stack-miri",
        "extension-miri",
        "foundation",
    ]:
        if n == "foundation":
            data = Path("target/miri38.log").read_bytes()
            text = data.decode("utf16" if data.startswith(b"\xff\xfe") else "utf8")
            text = text[text.index("running 4 tests") :]
            assert len(tests(text)) == 4
        else:
            text = (B / (n + ".txt")).read_text(encoding="utf8")
            old = (A / (n + ".txt")).read_text(encoding="utf8")
            assert tests(text) == tests(old) and tests(text), n
        ok = sum(
            map(
                int,
                re.findall(
                    r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;", text
                ),
            )
        )
        assert ok == len(tests(text)), n
        count += ok
        (dest / (n.replace("/", "-") + ".txt")).write_text(
            text.strip() + "\n", newline="\n", encoding="utf8"
        )
    assert count == 50, count
    print(count, "Miri PASS")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    inventory()
    for item in read(OUT / "inputs.csv"):
        if item["path"].startswith("tools/"):
            continue
        f = W / item["path"]
        assert (
            hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            == item["lf_sha256"]
        ), f
    pins = json.loads((W / "target/pins36.json").read_bytes())
    assert (
        pins == json.loads(Path("results/paper/r27/inputs.json").read_bytes())
        and len(pins) == 19
    )
    (OUT / "pins.json").write_text(
        json.dumps(pins, sort_keys=True, indent=2) + "\n", newline="\n"
    )
    (OUT / "version.txt").write_text(
        (B / "miri/version.txt").read_text().strip() + "\n", newline="\n"
    )
    table(
        "driver.csv",
        "path lf_sha256",
        [
            [
                p.as_posix(),
                hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            ]
            for p in sorted(Path("tools/r38").rglob("*"))
            if p.suffix in {".py", ".rs", ".json", ".mjs"}
        ],
    )
    archive()
    miri()
    assert (
        len(read(OUT / "external.csv")) == 4
        and len(json.loads((OUT / "rejections.json").read_bytes())) == 10
    )
    (OUT / "sha256.json").write_text(
        json.dumps(
            {
                p.relative_to(OUT)
                .as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n"))
                .hexdigest()
                for p in sorted(OUT.rglob("*"))
                if p.is_file() and p.name != "sha256.json"
            },
            indent=2,
        )
        + "\n",
        newline="\n",
    )
