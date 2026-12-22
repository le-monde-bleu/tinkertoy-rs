"""P6 offline analysis. Reconstruct service costs independently of firmware counters."""

import collections
import csv
import hashlib
import io
import json
import struct
import sys
from p6_matrix import ROOT, TRIALS, profiles, plan, EXPECTED
from measure import ELFFile, BASE, layout


def digest(b):
    return hashlib.sha256(b).hexdigest()


def costs(raw, counts):
    steps = list(struct.iter_unpack("<Q6I", raw[:-8]))
    assert steps[0][-1] == 0 and len(steps) % 2 == 1
    assert struct.unpack("<Q", raw[-8:])[0] >= steps[-1][0]
    pairs = list(zip(steps[1::2], steps[2::2]))
    assert all(a[-1] == 11 and b[-1] == 0 and b[0] > a[0] for a, b in pairs)
    # Discard bootstrap SVC and the final DONE write, keeping snapshot SVC 12.
    assert pairs[-1][0][4] == 4 and pairs[-2][0][4] == 12
    samples = collections.defaultdict(list)
    changes = collections.Counter()
    for enter, leave in pairs[1:-1]:
        code = enter[4]
        # On this build the aligned exception frame uses 32 hardware bytes.
        # Returning to another PC or stack instead of the original SVC continuation
        # is a handoff, including a sibling on a reused shared stack.
        if leave[2] != enter[1] + 2 or leave[5] != enter[5] + 32:
            changes[code] += 1
        samples[code].append(leave[0] - enter[0])
    assert sum(counts[:13]) == len(pairs) - 2
    assert [len(samples[i]) for i in range(13)] == list(counts[:13])
    assert [changes[i] for i in [1, 2, 6, 9]] == list(counts[13:])
    assert sum(changes.values()) == sum(counts[13:])
    summary = []
    for code, v in sorted(samples.items()):
        if v:
            summary.append([code, len(v), changes[code], min(v), max(v), sum(v)])
    return summary, pairs[0][1][0] - pairs[0][0][0]


def one(folder, features, i, hashes):
    def load(name):
        p = folder / name
        raw = p.read_bytes()
        hashes[p.relative_to(ROOT).as_posix()] = digest(raw)
        return raw

    assert load(f"{i}.uart") == EXPECTED
    ram = load(f"{i}.ram")
    assert len(ram) == 8192
    elf = ELFFile(io.BytesIO(load("image.elf")))
    assert elf["e_machine"] == "EM_ARM"
    symbols = list(elf.get_section_by_name(".symtab").iter_symbols())

    def words(marker, n):
        (sym,) = [s for s in symbols if marker in s.name]
        assert sym["st_size"] >= n * 4 and sym["st_value"] >= BASE
        return struct.unpack_from(f"<{n}I", ram, sym["st_value"] - BASE)

    counts = words("MATRIX_COUNTS", 17)
    assert counts[:9] == (16, 48, 48, 32, 16, 0, 144, 32, 0) and counts[10:13] == (
        0,
        0,
        1,
    )
    assert counts[14] == 48
    heap = (0,) * 5
    if "sparse" in features or "retain" in features:
        heap = words("HEAP_RECORD", 5)
        live, peak, alloc, free, failed = heap
        assert failed == 0 and 0 <= live <= peak <= 1024 and alloc >= free
        assert (live > 0) == ("retain" in features) == (alloc > free)
    else:
        assert not any(s.name == "HEAP_RECORD" for s in symbols)
    svc, boot = costs(load("edges.bin" if not i else f"edges{i}.bin"), counts)
    flash, static, msp, psps = layout(folder / "image.elf")
    data = elf.get_section_by_name(".data")
    flash += data.data_size if data else 0

    def peak(pair):
        begin, end = pair
        assert 0 <= begin < end <= 8192
        window = ram[begin:end]
        value = len(window.lstrip(b"\xa5"))
        assert 0 < value < len(window)
        return value

    assert len(psps) == (3 if "threads" in features else 1)
    assert psps[-1][1] <= msp[0]
    stacks = elf.get_section_by_name(".stacks").data_size
    assert stacks == len(psps) * 1040
    return (
        dict(
            flash=flash,
            static=static,
            stack_pool=stacks,
            msp=peak(msp),
            psp0=peak(psps[0]),
            psp1=peak(psps[1]) if len(psps) > 1 else 0,
            psp2=peak(psps[2]) if len(psps) > 1 else 0,
            heap_live=heap[0],
            heap_peak=heap[1],
            allocs=heap[2],
            frees=heap[3],
            svc=sum(counts[:13]),
            switches=sum(counts[13:]),
            svc_insns=sum(row[-1] for row in svc),
            boot_svc_insns=boot,
        ),
        svc,
    )


def verify(write):
    hashes = {}
    summary = {}
    services = []
    reject = json.loads((ROOT / "reject.json").read_bytes())
    build = json.loads((ROOT / "build.json").read_bytes())
    assert {k: v["reason"] for k, v in reject.items()} == plan["reject"]
    assert {k: v["features"] for k, v in build["linked"].items()} == profiles
    assert build["inputs"] and all(
        not v["edits"] for v in [*build["linked"].values(), *reject.values()]
    )
    for name, flags in profiles.items():
        runs = [one(ROOT / name, flags.split(","), i, hashes) for i in range(TRIALS)]
        assert all(run == runs[0] for run in runs), (name, runs)
        assert build["linked"][name]["sha256"] == hashes[name + "/image.elf"]
        summary[name], details = runs[0]
        services.extend([[name, *row] for row in details])

    def record(name, text):
        p = ROOT / name
        if write:
            p.write_text(text, encoding="utf8", newline="\n")
        assert p.read_text(encoding="utf8") == text, p

    def table(name, rows):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows(rows)
        record(name, buf.getvalue())

    keys = list(summary["thread"])
    table(
        "resources.csv",
        [["profile", *keys], *[[n, *d.values()] for n, d in summary.items()]],
    )
    table(
        "services.csv",
        [
            [
                "profile",
                "svc",
                "calls",
                "switches",
                "min_insns",
                "max_insns",
                "total_insns",
            ],
            *services,
        ],
    )
    diffs = [["profile", "baseline", *keys]]
    for n, d in summary.items():
        if n == "cooperative":
            continue
        reference = (
            "sparse"
            if n == "retained"
            else (
                "cooperative"
                if n in ("thread", "preemptive", "event_bitmap")
                else "thread"
            )
        )
        diffs.append([n, reference, *[d[k] - summary[reference][k] for k in keys]])
    table("delta.csv", diffs)
    table(
        "builds.csv",
        [
            ["features", "result", "profile_or_reason", "source_edits", "config_edits"],
            *[[v, "linked", k, 0, 0] for k, v in profiles.items()],
            *[[k, "rejected", v, 0, 0] for k, v in plan["reject"].items()],
        ],
    )
    record("hashes.json", json.dumps(hashes, sort_keys=True, indent=2) + "\n")
    print(
        "PASS",
        len(profiles),
        "images,",
        len(reject),
        "rejected,",
        len(profiles) * TRIALS,
        "RAM/trace pairs,",
        len(hashes),
        "hashes",
    )


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["capture"], ["check"]):
        raise SystemExit("use capture or check")
    verify(sys.argv[1] == "capture")
