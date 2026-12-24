"""Pinned-source review index. Intentionally for this revision, not a Rust parser."""

from pathlib import Path
import re, csv, hashlib

D = Path("tools/r45")
O = Path("results/foundation/r45")
B = O.parent / "r44"


def rows(p):
    with p.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def table(p, columns, data):
    with p.open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(columns.split())
        w.writerows(data)


def sha(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def index():
    pinned = {r["path"]: r["lf_sha256"] for r in rows(B / "inputs.csv")}
    for p, h in pinned.items():
        assert sha(Path(p)) == h, p
    rule = {}
    for s in (D / "obligations.txt").read_text().splitlines():
        if s.startswith("#"):
            continue
        file, names, *detail = s.split("|")
        assert len(detail) == 3
        for name in names.split():
            assert (file, name) not in rule
            rule[file, name] = detail
    used = set()
    entries = []
    for p in sorted(
        [
            *Path("src/foundation").glob("*.rs"),
            *Path("src/foundation").glob("*.s"),
            Path("src/storage/placement.rs"),
            Path("platforms/shared/arena.rs"),
        ]
    ):
        assert p.as_posix() in pinned
        for i, line in enumerate(p.read_text(encoding="utf8").splitlines(), 1):
            if line == "mod tests {":
                break
            if p.suffix == ".rs":
                m = re.search(
                    r'^\s*(?:pub(?:\(super\))? )?(?:const )?(?:unsafe )?(?:extern "[CRust]+" )?fn (\w+)',
                    line,
                )
                if not m:
                    if re.match(
                        r"^(?:pub(?:\(super\))? (?:struct|trait|enum|type)|#\[derive|(?:unsafe )?impl)",
                        line,
                    ):
                        inv = {
                            "lib": "F7 F8",
                            "grant": "F1 F2 F3 F9",
                            "irq": "F9 F11 F12",
                            "stacks": "F4 F5 F8",
                            "port": "F2 F6 F10",
                            "placement": "F1 F2 F12",
                            "runtime": "F7 F9 F10",
                            "arm": "F10",
                            "arena": "F1 F2 F3",
                        }[p.stem]
                        reason = (
                            "Copy and comparison of metadata or snapshots only; no new exclusive owner"
                            if line.startswith("#[derive")
                            else "See member obligations and module argument in R45.md"
                        )
                        entries.append(
                            [
                                p.as_posix(),
                                i,
                                line.strip(),
                                inv,
                                reason,
                                "no grant, frame or entry permit derived Copy",
                            ]
                        )
                    continue
            else:
                m = re.match(r"^([A-Za-z_]\w*)(?:\\n)?:", line)
                if (
                    not m
                    or m[1]
                    in "gdt gdtr idtr tss_desc tss idt done vectors stack_a_top stack_b_top user_top ring0_top kernel_top".split()
                ):
                    continue
            key = (p.stem, m[1])
            used.add(key)
            entries.append([p.as_posix(), i, line.strip(), *rule[key]])
    assert set(rule) == used, set(rule) - used
    return entries


def sites():
    groups = {
        "test": "F3 F12",
        "arena": "F1 F2",
        "frame": "F2 F4 F7 F8",
        "payload": "F2 F5 F9",
        "rx": "F5 F9 F11",
        "lock": "F9 F12",
        "heap": "F1 F2 F3",
        "window": "F6 F9",
        "trap": "F6 F7 F8",
        "state": "F4 F8 F9",
        "stop": "F12",
        "shim": "F7 F10",
        "vectors": "F7 F10",
        "io": "F9 F10",
    }
    out = []
    for r in rows(B / "sites.csv"):
        line = (
            Path(r["path"]).read_text(encoding="utf8").splitlines()[int(r["line"]) - 1]
        )
        assert "unsafe" in line
        out.append([*r.values(), groups[r["owner"]], line.strip()])
    return out


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    table(
        O / "interfaces.csv",
        "file line declaration invariants argument failure_or_trust",
        index(),
    )
    table(O / "sites.csv", "path line owner kind invariants declaration", sites())
    print(len(index()), len(sites()))
