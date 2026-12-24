"""Capture same-configuration R41/R42 pairs. No historical output is rewritten."""

import hashlib, json, re, sys, io, zipfile
from pathlib import Path
from audit42 import OUT, OLD, inventory, table, read

W = Path("target/r42")
B = W / "results/paper/r35"
R = B / "regression"
sys.path.insert(0, str(W / ".emu"))
from elftools.elf.elffile import ELFFile


def sha(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def compare(name, keys, metrics, left, right):
    rows = []
    for x, y in zip(left, right, strict=True):
        assert all(x[k] == y[k] for k in keys), (x, y)
        row = [x[k] for k in keys]
        for k in metrics:
            a, b = x[k], y[k]
            assert bool(a) == bool(b)
            row.extend([a, b, int(b) - int(a) if b else ""])
        if "sha256" in x:
            row.extend([x["sha256"], y["sha256"]])
        rows.append(row)
    labels = keys + [
        prefix + k for k in metrics for prefix in ["r41_", "r42_", "delta_"]
    ]
    if "sha256" in left[0]:
        labels += ["r41_sha256", "r42_sha256"]
    table(name, " ".join(labels), rows)


def costs():
    original = json.loads((OLD / "heap41.json").read_bytes())
    after = json.loads((R / "lifecycle/arm.json").read_bytes())
    for key in original:
        assert original[key]["heap"] == after[key]["heap"]
        assert original[key]["sha256"] == next(
            x["r41_sha256"]
            for x in read(OLD / "images.csv")
            if x["arch"] == "arm" and x["role"] == key
        )
    (OUT / "heap42.json").write_text(
        json.dumps({k: after[k] for k in original}, indent=2) + "\n", newline="\n"
    )
    for name, file in [
        ("images", "images"),
        ("active", "active"),
        ("matrix", "platforms/matrix"),
        ("cost", "pairs18/cost"),
    ]:
        old = read(OLD / (name + ".csv"))
        keys = [k for k in old[0] if not k.startswith(("delta_", "r41_", "r40_"))]
        metrics = [k[6:] for k in old[0] if k.startswith("delta_")]
        left = [
            {
                k.removeprefix("r41_"): v
                for k, v in row.items()
                if k.startswith("r41_") or k in keys
            }
            for row in old
        ]
        right = [
            r for r in read(R / (file + ".csv")) if r.get("stage", "after") == "after"
        ]
        compare(name + ".csv", keys, metrics, left, right)
    probes = json.loads((OUT / "probes41.json").read_bytes())
    for suite, baseline in probes.items():
        fields = list(baseline[0])
        start = next(i for i, k in enumerate(fields) if "flash" in k)
        compare(
            "probe-" + suite.split("/")[-1] + ".csv",
            fields[:start],
            fields[start : start + 3],
            baseline,
            read(R / (suite + ".csv")),
        )
    old = read(OUT / "model41.csv")
    now = read(R / "model/summary.csv")
    cols = ["flash_or_filesz", "static_ram_or_memsz", "msp", "psp"]
    compare(
        "model.csv",
        ["case", "arch", "cycle", "assembly_sha256"],
        cols,
        old,
        now,
    )
    selected = [
        r for r in now if r["case"] in ("heap", "buddy_heap", "bitmap_heap", "retain")
    ]
    assert len(selected) == 8 and len({r["cycle"] for r in selected}) == 1
    table("policies.csv", " ".join(now[0]), [list(r.values()) for r in selected])
    hist = read(OLD / "external.csv")
    clients = read(OUT / "external.csv")
    compare(
        "client-cost.csv",
        ["arch", "mode", "serial"],
        ["initialized", "writable"],
        hist,
        clients,
    )
    layouts = []
    sections = []
    for idx in (41, 42):
        base = Path("target/r41/results/paper/r35/regression") if idx == 41 else R
        if idx == 41 and not (base / "after.zip").exists():
            # R41 cached ELF observations are also included for stand-alone readback.
            layouts.extend([list(r.values()) for r in read(OUT / "layout41.csv")])
            sections.extend(
                [
                    list(r.values())
                    for r in read(OUT / "sections41.csv")
                    if r["round"] == "41"
                ]
            )
            continue
        with zipfile.ZipFile(base / "after.zip") as z:
            for role in ["dynamic", "retained", "full", "trim", "flat", "fifo"]:
                raw = z.read(role + ".elf")
                expected = next(
                    row
                    for row in read(OUT / "images.csv")
                    if row["arch"] == "arm" and row["role"] == role
                )
                assert hashlib.sha256(raw).hexdigest() == expected[f"r{idx}_sha256"]
                elf = ELFFile(io.BytesIO(raw))
                (state,) = [
                    s["st_size"]
                    for s in elf.get_section_by_name(".symtab").iter_symbols()
                    if "board7machine5STATE" in s.name
                ]
                data, bss = [
                    elf.get_section_by_name(k).data_size for k in (".data", ".bss")
                ]
                assert data + bss == int(expected[f"r{idx}_static_or_loaded_B"])
                layouts.append([idx, role, data, bss, state])
            for role in [
                "gateway",
                "dynamic",
                "retained",
                "monitor",
                "actuator",
                "lifecycle",
            ]:
                raw = z.read("pc-" + role + ".elf")
                (expected,) = [
                    r
                    for r in read(OUT / "images.csv")
                    if r["arch"] == "ia32" and r["role"] == role
                ]
                assert hashlib.sha256(raw).hexdigest() == expected[f"r{idx}_sha256"]
                elf = ELFFile(io.BytesIO(raw))
                sizes = [
                    elf.get_section_by_name(k).data_size
                    for k in (".text", ".rodata", ".data", ".bss")
                ]
                symbols = {
                    s.name: s["st_size"]
                    for s in elf.get_section_by_name(".symtab").iter_symbols()
                }
                funcs = [
                    sum(v for k, v in symbols.items() if f in k)
                    for f in (
                        "kmalloc",
                        "kfree",
                        "arena5STATE",
                        "wire6Output6append",
                        "wire9translate",
                        "len_mismatch_fail",
                    )
                ]
                sections.append([idx, role, *sizes, *funcs])
    table(
        "layout41.csv",
        "round role data bss state",
        [r for r in layouts if str(r[0]) == "41"],
    )
    table("layout.csv", "round role data bss state", layouts)
    table(
        "sections41.csv",
        "round role text rodata data bss kmalloc kfree heap_state append translate mismatch",
        [row for row in sections if str(row[0]) == "41"],
    )
    table(
        "sections.csv",
        "round role text rodata data bss kmalloc kfree heap_state append translate mismatch",
        sections,
    )


def suites():
    d = OUT / "miri"
    d.mkdir(exist_ok=True)

    def names(text):
        names = sorted(re.findall(r"^test (\S+) \.\.\. ", text, re.M))
        assert (
            names
            and "FAILED" not in text
            and len(names)
            == sum(
                map(
                    int,
                    re.findall(
                        r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;", text
                    ),
                )
            )
        )
        return names

    for key in [
        "miri/suites",
        *[f"miri/{x}" for x in "QTEP"],
        "cases/miri",
        "migration-miri",
        "stack-miri",
        "extension-miri",
        "foundation",
        "grants",
        "host",
        "stackmiri",
        "stackhost",
    ]:
        flat = key.replace("/", "-") + ".txt"
        if key in ("stackhost", "stackmiri", "foundation", "grants", "host"):
            log = {
                "foundation": "core",
                "grants": "miri",
                "host": "host",
                "stackhost": "stackhost",
                "stackmiri": "stackmiri",
            }[key]
            raw = Path("target/" + log + "42.log").read_bytes()
            text = raw.decode("utf16" if raw.startswith(b"\xff\xfe") else "utf8")
            text = text[text.index("running ") :]
        else:
            text = (B / (key + ".txt")).read_text(encoding="utf8")
        if key == "stackhost":
            assert (
                names(text) == names((d / "stackmiri.txt").read_text())
                and len(names(text)) == 14
            )
        elif key == "stackmiri":
            assert set(names((OLD / "miri" / flat).read_text())) <= set(names(text))
        elif key not in ("host", "stackmiri"):
            assert names(text) == names((OLD / "miri" / flat).read_text()), key
        elif key == "host":
            assert (
                names(text) == names((d / "grants.txt").read_text())
                and len(names(text)) == 7
            )
        ((OUT if key in ("host", "stackhost") else d) / flat).write_text(
            text.strip() + "\n", encoding="utf8", newline="\n"
        )
    assert sum(len(names(p.read_text())) for p in d.glob("*.txt")) == 71


def collect():
    inventory()
    # Host release gate only. The compiler, linker, approval data, and
    # third-party parsers are additional trust assumptions.
    rows_gate = []
    for name in ("certificate.py", "release.py"):
        gate = Path("tools/r42") / name
        lines = gate.read_text().splitlines()
        rows_gate.append(
            [
                gate.as_posix(),
                len(lines),
                sum(bool(l.strip()) and not l.lstrip().startswith("#") for l in lines),
            ]
        )
    table("release-gate.csv", "path lines nonblank_noncomment", rows_gate)
    for item in read(OUT / "inputs.csv"):
        assert sha(W / item["path"]) == item["lf_sha256"], item
    (OUT / "pins.json").write_text((W / "target/pins36.json").read_text(), newline="\n")
    (OUT / "miri-version.txt").write_text(
        (B / "miri/version.txt").read_text(), newline="\n"
    )
    assert json.loads((OUT / "pins.json").read_bytes()) == json.loads(
        (OLD / "pins.json").read_bytes()
    )
    rows = []
    for p in sorted(R.glob("*-run.csv")):
        rows.extend(
            [
                [p.name[:-8], str(i + 1), r["command"], r["exit"]]
                for i, r in enumerate(read(p))
            ]
        )
    assert rows == [list(r.values()) for r in read(OLD / "commands.csv")]
    table("commands.csv", "group step command exit", rows)
    costs()
    suites()
    table(
        "driver.csv",
        "path lf_sha256",
        [
            [p.as_posix(), sha(p)]
            for p in sorted(Path("tools/r42").rglob("*"))
            if "target" not in p.parts
            and p.is_file()
            and p.suffix in (".py", ".mjs", ".rs", ".toml", ".lock", ".json")
        ],
    )
    (OUT / "sha256.json").write_text(
        json.dumps(
            {
                p.relative_to(OUT).as_posix(): sha(p)
                for p in sorted(OUT.rglob("*"))
                if p.is_file() and p.name != "sha256.json"
            },
            indent=2,
        )
        + "\n",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    collect()
