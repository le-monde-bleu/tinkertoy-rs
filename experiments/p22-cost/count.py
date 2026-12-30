"""Paired kernel-side source audit. Run with python -B from the repository root."""

import csv
import json
import subprocess
import sys
from pathlib import Path

out = Path(__file__).resolve().parent
sys.path.insert(0, str(out.parent / "p1015"))
import table_vi as vi  # pinned C++ ranges, line filter and optional argv[1] reference path

rev = "c6d4740ee700c551a6892dd57eb9578173db7bfc"
events = {
    "systems/shared/event_port.rs": "B16-22,24-35 D23-23",
    "systems/shared/wire/src/lib.rs": "I23-29",
}
recipes = {
    "monitor": {
        **events,
        "systems/monitor/src/main.rs": "M12-14,77-94 B15-17,96-96 S18-18 C41-42,47-47 I43-45,59-76 A48-54 D57-58",
    },
    "actuator": {
        **events,
        "systems/actuator/src/main.rs": "M12-14,46-46,76-96 B15-17,98-98 S18-18 C42-43,48-48 I44-45,50-60,73-75 A62-68 D71-72",
        "apps/actuator/src/lib.rs": "M12-18",
    },
    "gateway": {
        "systems/gateway/src/main.rs": "T10-13 M20-35,61-94 C37-38 B40-40,42-51,55-57,144-144 A41-41,52-54,59-59 D126-136,138-139,141-143 I137-137,140-140",
        "systems/gateway/src/lib.rs": "S11-11,13-15,21-21 C12-12,17-17,19-20,22-22 T18-18",
        "systems/gateway/src/controller.rs": "C7-10,37-37,39-39,43-44,47-49,51-51,57-59,69-81 S38-38,45-45,50-50 T14-34,40-41,52-53 A60-68 I82-100 M101-116",
    },
}


# For a projected single path retain the shared generic controller unchanged.
def gateway_only(file, n):
    if file == "main.rs":
        if n in (10, 12, 22, 24, 31, 33, 68, 75, 83, 91):
            return "cfg"
        if n in (11, 13, 23, 34) or 69 <= n <= 82:
            return "batch"
        if n in (25, 32) or 84 <= n <= 94:
            return "word"
    if file == "controller.rs":
        if 19 <= n <= 25 or n >= 101:
            return "word"
        if 26 <= n <= 34 or 69 <= n <= 71:
            return "batch"
    if file == "lib.rs" and n == 18:
        return "word"
    return "common"


def tag(spec, n):
    for part in spec.split():
        for span in part[1:].split(","):
            lo, hi = span.split("-")
            if int(lo) <= n <= int(hi or n):
                return "B" if part[0] == "H" else part[0]
    raise ValueError(n)


def extract(role, cpp, folder, specs):
    audit = vi.audit(folder, specs, cpp)
    files = audit["files"]
    rows = {}
    for f, manifest in files.items():
        if not cpp:
            frozen = subprocess.check_output(["git", "show", f"{rev}:{f}"])
            assert frozen.replace(b"\r\n", b"\n") == Path(f).read_bytes().replace(
                b"\r\n", b"\n"
            ), f
        lines = (folder / f).read_text(encoding="utf8").splitlines()
        for n in manifest["substantive"]:
            # Sole purpose of this else is a diagnostic. The literal continues a passert.
            if cpp and (role, f, n) in {
                ("monitor", "EventDispatcher.hpp", 64),
                ("gateway", "Main.cpp", 116),
            }:
                continue
            code = tag(specs[f], n)
            if cpp and role == "actuator" and (f, n) == ("EventDispatcher.hpp", 51):
                code = "M"  # gate state, like Gate in Rust
            mode = (
                gateway_only(Path(f).name, n)
                if not cpp and role == "gateway"
                else "common"
            )
            rows[f, n] = (code, lines[n - 1].split("//")[0].strip(), mode)
    return rows, {f: m["sha256"] for f, m in files.items()}, audit["counts"]


def match(a, b):
    """Longest common subsequence, returning physical line pairs."""
    x, y = list(a), list(b)
    dp = [[0] * (len(y) + 1) for _ in range(len(x) + 1)]

    def same(i, j):
        return a[x[i - 1]][:2] == b[y[j - 1]][:2]

    for i in range(1, len(x) + 1):
        for j in range(1, len(y) + 1):
            dp[i][j] = (
                dp[i - 1][j - 1] + 1 if same(i, j) else max(dp[i - 1][j], dp[i][j - 1])
            )
    i, j = len(x), len(y)
    pairs = {}
    while i and j:
        if same(i, j):
            pairs[x[i - 1]] = y[j - 1]
            i, j = i - 1, j - 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            i -= 1
        else:
            j -= 1
    assert len(pairs) == dp[-1][-1]
    return pairs


def delta(a, b):
    # Pair only corresponding files, never search the entire repository for matching snippets.
    def group(rows):
        files = {}
        for k, v in rows.items():
            f = k[0]
            key = "main.rs" if f.endswith("/src/main.rs") else f
            files.setdefault(key, {})[k] = v
        return files

    left, right = group(a), group(b)
    pairs = {}
    for f in left.keys() & right.keys():
        pairs.update(match(left[f], right[f]))
    shared = sum(
        k == v and k[0].startswith("systems/shared/") for k, v in pairs.items()
    )
    add, remove = len(b) - len(pairs), len(a) - len(pairs)
    assert len(a) + add - remove == len(b)
    return [shared, len(pairs) - shared, add, remove], pairs


def run():
    data, hashes, sensitivity = {}, {}, {}
    for i, (role, path) in enumerate(zip(recipes, ["Moisture", "Actuator", "Gateway"])):
        for lang in ["cpp", "p22"]:
            cpp = lang == "cpp"
            folder = vi.ref / ("Kernel-" + path) / "Sources" if cpp else Path(".")
            key = lang + "-" + role
            data[key], hashes[key], check = extract(
                role, cpp, folder, vi.cpp_ranges(i) if cpp else recipes[role]
            )
            helpers = sum(check["substantive"]) - sum(check["no_board_helpers"])
            sensitivity[key] = dict(
                physical_slice=sum(check["no_diagnostics"])
                - (sum(check["substantive"]) - len(data[key])),
                without_board_helpers=len(data[key]) - helpers,
            )
    print(sensitivity)
    g = data["p22-gateway"]
    for mode in ["batch", "word"]:
        data[mode] = {k: v for k, v in g.items() if v[2] in ("common", mode)}
    totals = {
        key: [sum(r[0] == c for r in rows.values()) for c in vi.codes]
        for key, rows in data.items()
    }
    for k, rows in data.items():
        assert sum(totals[k]) == len(rows)
        print(k, totals[k], len(rows))
    edits = {}
    for key, rows in data.items():
        if key.startswith("p22-"):
            for f, n in rows:
                assert (
                    not Path(f)
                    .read_text(encoding="utf8")
                    .splitlines()[n - 1]
                    .strip()
                    .startswith(("use ", "pub use ", "mod "))
                ), (f, n)
    assert len(g) == len(set(data["batch"]) | set(data["word"])) + sum(
        v[2] == "cfg" for v in g.values()
    )
    with (out / "changes.csv").open("w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(
            ["from", "to", "action", "old_file", "old_line", "new_file", "new_line"]
        )
        for old, new in [
            ("cpp-monitor", "cpp-actuator"),
            ("p22-monitor", "p22-actuator"),
            ("cpp-monitor", "cpp-gateway"),
            ("p22-monitor", "batch"),
            ("p22-monitor", "word"),
            ("p22-monitor", "p22-gateway"),
            ("word", "batch"),
            ("word", "p22-gateway"),
        ]:
            counts, pairs = delta(data[old], data[new])
            edits[old + "->" + new] = counts
            print(old, new, counts)
            for k in data[old]:
                w.writerow(
                    [
                        old,
                        new,
                        "keep" if k in pairs else "remove",
                        *k,
                        *pairs.get(k, ("", "")),
                    ]
                )
            kept = set(pairs.values())
            for k in data[new]:
                if k not in kept:
                    w.writerow([old, new, "add", "", "", *k])
    with (out / "lines.csv").open("w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["system", "file", "line", "category", "path"])
        for key in hashes:
            for (f, n), (c, _, mode) in data[key].items():
                w.writerow([key, f, n, vi.categories[vi.codes.index(c)], mode])
    result = dict(
        p22=rev,
        sha256=hashes,
        categories=vi.categories,
        paper=vi.paper,
        counts=totals,
        sensitivity=sensitivity,
        edit_columns=["shared", "retained", "added", "removed"],
        edits=edits,
    )
    (out / "summary.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    run()
