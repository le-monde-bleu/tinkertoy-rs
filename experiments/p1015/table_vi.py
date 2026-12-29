"""Paired Table VI source audit. Run at repo root with unmodified author trees."""

import hashlib, json, re, sys
from pathlib import Path

base = Path(__file__).parent
ref = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("../tinkertoy-rs/target/ref")
rust = Path("systems/irrigation/src")
pins = json.loads((base.parent / "p10/results/report.json").read_bytes())["counts"][
    "cpp_nodes"
]["inputs"]
categories = [
    "Scheduler",
    "TCB",
    "Controller",
    "Mapper",
    "Dispatcher",
    "ISR",
    "Init Tasks",
    "Startup",
]
paper = [
    [8, 1, 1, 21, 2, 12, 7, 13],
    [8, 1, 1, 23, 2, 36, 7, 12],
    [8, 29, 14, 17, 1, 29, 13, 11],
]
# S scheduler, T task state, C controller, M mapping + service bodies,
# D dispatch, I IRQ, A task init, B boot. H = board setup subset of B.
codes = "STCMDIAB"


def cpp_ranges(i):
    task = "Event" if i < 2 else "Thread"
    return {
        task + "Scheduler.hpp": "S1-",
        task + "ControlBlock.hpp": "T1-",
        task + "Controller.hpp": "C1-",
        task
        + "Dispatcher.hpp": [
            "C23-31 M36-45 I47-92 M94-113,126-167,172-184 D189-195",
            "C23-31 M36-45 I48-100 M102-121,134-197,202-217 D222-228",
            "M22-25 I27-80 M82-103,116-137,142-152 D157-157",
        ][i],
        "Main.cpp": [
            "T22-22 S27-27 C32-32 B37-52 H53-113 A114-145 B149-",
            "T23-23 S28-28 C33-33 B38-53 H54-103 A104-135 B139-",
            "S23-23 C28-28 B33-48 H49-98 A99-131,138-141 B143-",
        ][i],
        "Syscall.hpp": ["M13-21", "M13-24", "M13-18"][i],
        **({"User.hpp": ["A21-27", "A23-29"][i]} if i < 2 else {}),
    }


def rust_ranges(i):
    if i == 2:
        return {
            "gateway.rs": "M11-38 C46-48 B49-60,64-67,69-69,99-99 A61-63,68-68 D81-91,93-94,96-98 I92-92,95-95",
            "lib.rs": "C33-37,44-44,50-51,53-53,59-65,104-104 S41-41,45-45,52-52,54-54 T46-49,55-58,82-90 A66-74 M75-81 I91-103",
        }
    return {
        ["monitor.rs", "actuator.rs"][i]: [
            "M11-13,76-87 B36-38,92-92 C39-39,44-44 S40-40 I41-43,60-75 A45-54 D55-59,88-91",
            "M11-13,78-94 B37-39,97-97 C40-40,45-46 S41-41 I42-44,48-59 A60-68 D69-77,95-96",
        ][i],
        "lib.rs": "I11-32",
        "event_port.rs": "D15-21 B23-42",
        **({"../../../apps/actuator/src/lib.rs": "M12-18"} if i == 1 else {}),
    }


def audit(folder, ranges, cpp):
    counts = {
        name: [0] * 8
        for name in ["physical", "no_diagnostics", "substantive", "no_board_helpers"]
    }
    manifest = {}
    for f, spec in ranges.items():
        data = (folder / f).read_bytes().replace(b"\r\n", b"\n")
        digest = hashlib.sha256(data).hexdigest()
        if cpp:
            assert pins[(folder / f).relative_to(ref).as_posix()] == digest
        lines = re.sub(
            r"/\*.*?\*/", lambda m: "\n" * m[0].count("\n"), data.decode(), flags=re.S
        ).splitlines()
        selected = {}
        for part in spec.split():
            for span in part[1:].split(","):
                lo, hi = span.split("-")
                for j in range(int(lo), int(hi or len(lines)) + 1):
                    assert j not in selected and j <= len(lines), (f, j)
                    selected[j] = part[0]
        used = []
        for j, tag in sorted(selected.items()):
            s = lines[j - 1].split("//")[0].strip()
            if not s or cpp and s.startswith("#"):
                continue
            if f == "Syscall.hpp" and "int Print =" in s:
                continue
            k = codes.index("B" if tag == "H" else tag)
            counts["physical"][k] += 1
            if re.match(r"(pinfo|pmesg|pwarning|kprintf|debug_assert_eq!)\(", s):
                continue
            if f == "ThreadDispatcher.hpp" and j in (36, 48, 62):
                continue  # debug tid and two continuations
            counts["no_diagnostics"][k] += 1
            if s.startswith(("use ", "using namespace ")):
                continue
            if re.fullmatch(r"[{}(),;\s]+", s):
                continue
            counts["substantive"][k] += 1
            if tag != "H":
                counts["no_board_helpers"][k] += 1
            used.append(j)
        manifest[f] = dict(sha256=digest, ranges=spec, substantive=used)
    return dict(counts=counts, files=manifest)


if not __debug__:
    raise SystemExit("enable assertions")
if __name__ == "__main__":
    result = {"categories": categories}
    for i, (role, name) in enumerate(
        zip(["monitor", "actuator", "gateway"], ["Moisture", "Actuator", "Gateway"])
    ):
        entry = result[role] = dict(
            paper=paper[i],
            cpp=audit(ref / ("Kernel-" + name) / "Sources", cpp_ranges(i), True),
            rust=audit(rust, rust_ranges(i), False),
        )
        for lang in ["cpp", "rust"]:
            rows = entry[lang]["counts"]
            print(role, lang, rows["substantive"], {k: sum(v) for k, v in rows.items()})
        assert sum(entry["rust"]["counts"]["physical"]) == [107, 116, 134][i]
    (base / "results/table-vi.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )
