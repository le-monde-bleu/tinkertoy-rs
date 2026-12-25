"""Read-only replay of N2 tables. Use --seal after reviewing a fresh experiment."""

import csv, json, hashlib, sys
from pathlib import Path

OUT = Path("results/native/n2")


def read(name):
    return json.loads((OUT / name).read_bytes())


def verify():
    iso = read("isolation.json")
    raw = read("images.json")
    tables = list(csv.DictReader((OUT / "sizes.csv").read_text().splitlines()))
    expected = json.loads((OUT.parent / "n1/traces.json").read_bytes())
    assert iso["missing_flags"] == "rejected"
    assert not any(
        p.startswith(("sdk/", "tools/")) or p.endswith((".py", "system.toml"))
        for p in iso["sources"]
    )
    for x in iso["images"]:
        a = {"thumbv7m-none-eabi": "arm", "i686-unknown-linux-gnu": "ia32"}[x["target"]]
        assert raw[x["variant"] + "-" + a]["sha256"] == x["sha256"]
    assert len(iso["images"]) == 4
    assert len(tables) == len(raw) == 7
    names = set()
    for row in tables:
        arch = row["arch"]
        key = row["mode"] + "-" + arch
        assert key not in names
        names.add(key)
        image = raw[key]
        assert row["sha256"] == image["sha256"]
        assert int(row["function_symbol_bytes"]) == image["function_symbol_bytes"]
        boots = image["boots"]
        assert len(boots) == int(row["boots"]) == (10 if arch == "arm" else 3)
        assert all(b["frames"] == expected[f"pipeline/{arch}/default"] for b in boots)
        if arch == "arm":
            assert image["boot"] == {"reset": 93, "msp": 0x20002000, "switch": 155}
            assert image["sections"][".stacks"] == 1040
            sizes = [
                image["sections"][".text"] + 92,
                image["sections"][".bss"] + image["sections"][".data"],
            ]
        else:
            assert image["boot"]["start"] == 0x10000C
            sizes = [sum(seg[i] for seg in image["loads"]) for i in [1, 2]]
        assert all(b["sizes"][:2] == sizes for b in boots)
        assert [
            row[k]
            for k in (
                "flash_or_filesz",
                "static_or_memsz",
                "msp_watermark",
                "task_watermark",
            )
        ] == [str(max(c)) for c in zip(*(b["sizes"] for b in boots))]
    assert raw["sdk-arm"]["sections"] == raw["native-arm"]["sections"]
    assert raw["mapped-ia32"]["sections"] == raw["native-ia32"]["sections"]
    assert names == set(raw)
    assert len(raw) == 7
    files = [
        *OUT.glob("*.csv"),
        OUT / "images.json",
        OUT / "isolation.json",
        *Path("tools/n2").glob("*.py"),
        *Path("tools/n2").glob("*.ps1"),
    ]
    files += [Path(p) for p in iso["sources"]]
    hashes = {
        p.as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in files
    }
    if "--seal" in sys.argv:
        (OUT / "manifest.json").write_text(
            json.dumps(hashes, sort_keys=True, indent=2) + "\n", newline="\n"
        )
    assert read("manifest.json") == hashes
    print(
        "N2 verified: 7 ELF records, 42 boots, 4 clean native builds, missing flags rejected"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    verify()
