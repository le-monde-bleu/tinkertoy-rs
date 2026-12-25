"""Collect with --collect PATH_TO_LEGACY_CLONE, or check archived evidence offline."""

import csv, json, sys, hashlib, re
from pathlib import Path

D = Path("results/native/n3")
W = Path("target/n3")


def read(p):
    return json.loads(p.read_bytes())


def dump(p, v):
    p.write_text(json.dumps(v, sort_keys=True, indent=2) + "\n", newline="\n")


def table(p, rows):
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def rows(p):
    return list(csv.DictReader(p.read_text().splitlines()))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def config(role, features):
    if role == "pipeline":
        return dict(
            role=role,
            **{
                k: a if a in features else b
                for k, a, b in [
                    ("registry", "dense", "sparse"),
                    ("controller", "dynamic", "fixed"),
                    ("scheduler", "multi", "scan"),
                    ("queue", "shift", "circular"),
                    ("pool", "slots", "bitmap"),
                ]
            }
        )
    return dict(role=role, registry=features[0] if features else "full")


def collect(clone):
    sys.path.insert(0, "tools/n2")
    from replay import board

    D.mkdir(exist_ok=True, parents=True)
    images = {}
    for folder in W.glob("*-*"):
        if not folder.is_dir():
            continue
        for p in folder.glob("*.json"):
            if p.stem == "records":
                continue
            rec = read(p)
            elf = p.with_suffix(".elf")
            assert sha(elf) == rec["sha256"]
            if len(rec["frames"][0][1]) == 16:
                rec["stack"] = board.stack(elf, folder.name.split("-")[-1])
            with elf.open("rb") as f:
                syms = board.ELFFile(f).get_section_by_name(".symtab")
                names = [
                    s.name
                    for s in syms.iter_symbols()
                    if s["st_info"].type == "STT_FUNC"
                ]
                rec["markers"] = [
                    x
                    for x in [
                        "6reader",
                        "3dry",
                        "4open",
                        "5alert",
                        "iot_fixed",
                        "iot_scan",
                        "iot_fifo",
                        "iot_pool",
                        "iot_table",
                    ]
                    if any(x in n for n in names)
                ]
            images[folder.name + "/" + p.stem] = rec
    dump(D / "images.json", images)
    dump(
        D / "isolation.json",
        {
            k: read(W / (k + "-inputs.json"))
            for k in ["monitor", "actuator", "pipeline", "downstream"]
        },
    )
    old = clone / "results/paper/r35"
    table(
        D / "regression.csv",
        [
            dict(group=f.stem, **r)
            for f in sorted((old / "regression").glob("*-run.csv"))
            for r in rows(f)
        ],
    )
    miri = {}
    for p in [
        *sorted((old / "miri").glob("*.txt")),
        *sorted(old.glob("*-miri.txt")),
        old / "cases/miri.txt",
        Path("target/miri3off.log"),
    ]:
        miri[p.name] = [
            s.strip()
            for s in p.read_text().splitlines()
            if s.startswith(("test ", "miri "))
        ]
    dump(D / "miri.json", miri)


def verify():
    data = read(D / "images.json")
    assert len(data) == 98, len(data)
    configs = {
        (r["arch"], r["config"]): r
        for r in rows(D.parent / "n1/candidates.csv")
        if r["role"] in ["pipeline", "monitor", "actuator"]
    }
    seen = set()
    metrics = []
    for key, rec in sorted(data.items()):
        name, case = key.split("/")
        role, arch = name.rsplit("-", 1)
        marks = set(rec["markers"])
        base = role.removeprefix("iso-")
        if base == "legacy":
            base = case.split("-")[0]
        if base in ["bridge", "client", "downstream"]:
            base = "pipeline"
        if role not in ["legacy", "bridge"]:
            if base != "monitor":
                assert not marks.intersection(["6reader", "3dry"]), key
            if base != "actuator":
                assert not marks.intersection(["4open", "5alert"]), key
        features = rec.get("features", [])
        n1 = ""
        if role in ["pipeline", "monitor", "actuator"]:
            k = arch, json.dumps(config(role, features), sort_keys=True)
            assert configs[k]["result"] == "plan" and k not in seen
            seen.add(k)
            n1 = configs[k]["case"]
            for feature, unused in [
                ("dense", "iot_table"),
                ("dynamic", "iot_fixed"),
                ("multi", "iot_scan"),
                ("shift", "iot_fifo"),
                ("slots", "iot_pool"),
            ]:
                if feature in features:
                    assert unused not in marks, (key, unused)
        if role == "bridge" and arch == "arm":
            assert "6reader" in marks
        if role.startswith("iso-"):
            original = (
                ("client" if role == "iso-downstream" else base) + "-" + arch + "/0"
            )
            assert rec["frames"][1:] == data[original]["frames"][1:]
        ref = read(D.parent / "n1/traces.json")[base + "/" + arch + "/default"]
        frames = rec["frames"]
        if arch == "ia32" and base == "pipeline":
            assert frames == ref
        else:
            assert (
                frames
                == [["", ref[0][1][:8] + rec["stack"].to_bytes(4, "little").hex()]]
                + ref[1:]
            ), key
        a, b, c, d = rec["sizes"]
        metrics.append(
            dict(
                image=key,
                n1_case=n1,
                features="+".join(features),
                flash_or_filesz=a,
                static_or_memsz=b,
                msp=c,
                task=d,
                sha256=rec["sha256"],
            )
        )
    assert len(seen) == len(configs) == 74
    for r in rows(D.parent / "n2/sizes.csv"):
        if r["mode"] == "native":
            assert list(map(str, data["bridge-" + r["arch"] + "/0"]["sizes"])) == [
                r[i]
                for i in [
                    "flash_or_filesz",
                    "static_or_memsz",
                    "msp_watermark",
                    "task_watermark",
                ]
            ]
    iso = read(D / "isolation.json")
    for name, info in iso.items():
        role = "pipeline" if name == "downstream" else name
        assert (
            info["rejection"]
            == dict(
                monitor=["E0046", "notify"],
                actuator=["choose one registry"],
                downstream=["E0277", "Queue<Job>"],
                pipeline=[],
            )[name]
        )
        for p, expected in info["inputs"].items():
            raw = Path(p).read_bytes().replace(b"\r\n", b"\n")
            assert expected.lower() in {
                hashlib.sha256(b).hexdigest()
                for b in (raw, raw.replace(b"\n", b"\r\n"))
            }, p
            assert not p.startswith(
                ("sdk/", "tools/", "platforms/shared/")
            ) and not p.endswith((".py", "system.toml"))
            if p.startswith("apps/"):
                assert p.startswith("apps/" + role + "/")
            if name == "downstream":
                assert not p.startswith("components/fifo/")
    reg = rows(D / "regression.csv")
    assert (
        len(reg) == 59
        and len({x["group"] for x in reg}) == 18
        and all(x["exit"] == "0" for x in reg)
    )
    counts = {
        p: sum(
            map(
                int,
                re.findall(
                    r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;",
                    " ".join(lines),
                ),
            )
        )
        for p, lines in read(D / "miri.json").items()
    }
    assert counts.pop("miri3off.log") == 1 and sum(counts.values()) == 46, counts
    if len(sys.argv) > 1:
        table(D / "sizes.csv", metrics)
    assert rows(D / "sizes.csv") == [{k: str(v) for k, v in r.items()} for r in metrics]
    print(
        "N3 PASS: 74 R36 plans + 2 external + 8 isolated + 2 bridge + 12 SDK, 59 legacy commands, 46+1 Miri"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if len(sys.argv) > 1:
        assert len(sys.argv) == 3 and sys.argv[1] == "--collect"
        collect(Path(sys.argv[2]))
    verify()
