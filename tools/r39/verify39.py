"""Check the R39 archive and current sources without a build cache."""

from audit39 import OLD, OUT, read
import json, re, hashlib
from pathlib import Path


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main():
    expected = json.loads((OUT / "sha256.json").read_bytes())
    assert expected == {
        p.relative_to(OUT).as_posix(): digest(p)
        for p in OUT.rglob("*")
        if p.is_file() and p.name != "sha256.json"
    }
    for path in ["inputs.csv", "driver.csv"]:
        for row in read(OUT / path):
            assert digest(Path(row["path"])) == row["lf_sha256"], row["path"]
    assert json.loads((OUT / "pins.json").read_bytes()) == json.loads(
        (OLD / "pins.json").read_bytes()
    )
    assert (OUT / "miri-version.txt").read_text().strip() == (
        OLD / "version.txt"
    ).read_text().strip()
    assert read(OUT / "commands.csv") == read(OLD / "commands.csv")
    assert json.loads((OUT / "graphs.json").read_bytes()) == json.loads(
        (OLD / "graphs.json").read_bytes()
    )
    assert len(read(OUT / "sites.csv")) == len(read(OLD / "sites.csv"))
    for item, n in [
        ("images", 16),
        ("active", 3),
        ("matrix", 20),
        ("model", 30),
        ("cost", 34),
    ]:
        rs = read(OUT / (item + ".csv"))
        assert len(rs) == n
        for row in rs:
            for k, d in row.items():
                if k.startswith("delta_") and d:
                    assert int(d) == int(row["r39_" + k[6:]]) - int(row["r38_" + k[6:]])
                    if item in ("active", "cost"):
                        assert int(d) == 0
    policies = read(OUT / "policies.csv")
    assert {(r["case"], r["arch"]) for r in policies} == {
        (c, a)
        for c in ("heap", "bitmap_heap", "buddy_heap", "retain")
        for a in ("arm", "ia32")
    }
    assert len({r["cycle"] for r in policies}) == 1
    assert json.loads((OUT / "rejections.json").read_bytes()) == json.loads(
        (OLD / "rejections.json").read_bytes()
    )
    assert len(json.loads((OUT / "grant-rejections.json").read_bytes())) == 5
    assert [
        (r["arch"], r["mode"], r["serial"]) for r in read(OLD / "external.csv")
    ] == [(r["arch"], r["mode"], r["serial"]) for r in read(OUT / "external.csv")]

    def passed(p):
        t = p.read_text()
        assert "FAILED" not in t
        count = sum(
            map(
                int,
                re.findall(r"test result: ok\. (\d+) passed; 0 failed; 0 ignored;", t),
            )
        )
        names = sorted(re.findall(r"^test (\S+) \.\.\. ", t, re.M))
        assert len(names) == count and count
        return names

    for p in (OLD / "miri").glob("*.txt"):
        assert passed(p) == passed(OUT / "miri" / p.name)
    assert passed(OUT / "host.txt") == passed(OUT / "miri/grants.txt")
    assert sum(len(passed(p)) for p in (OUT / "miri").glob("*.txt")) == 57
    print(
        "R39 PASS:",
        len(expected),
        "files, 18 groups / 59 commands, 57 Miri, 32 model boots, 4 clients",
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    main()
