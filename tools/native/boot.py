"""Rebuild the R36 SDK defaults in isolation, then replay known wire protocols."""

from pathlib import Path
import csv, hashlib, json, os, sys

sys.path[:0] = ["tools/route_a", "sdk", "tools/paper"]
import catalog, compose, model21 as model, platform20 as board, edge24
from compare23 import measure

OUT = Path("results/native/n1")


def run(role, arch, mode):
    app = Path("apps") / role
    opts = (
        {}
        if mode == "default"
        else dict(
            mode=mode,
            manual=(
                "both"
                if mode == "manual" and role == "lifecycle"
                else "none" if mode == "manual" else None
            ),
        )
    )
    plan = compose.checked_plan(app, arch, **opts)
    case = f"n1-{role}-{arch}-{mode}"
    name = "lifecycle" if role == "lifecycle" else "monitor"
    image = Path("target", case, name + ".elf")
    compose.build(app, image, arch, **opts)
    addr = (
        None
        if role == "gateway" or role == "pipeline" and arch == "ia32"
        else board.stack(image, arch)
    )
    with board.pc(role, image) if arch == "ia32" else board.device(case, name) as sock:
        sock.settimeout(15)
        if role == "edge":
            board.receive(sock, board.message(0, addr))
            log = []
            edge24.drive(sock, addr, 1024 if arch == "arm" else 4096, True, True, log)
        elif role == "lifecycle":
            log = board.receive(
                sock, model.oracle(plan["config"]["scheduler"]).encode()
            ).decode()
        elif role == "thermal":
            ref = json.loads(
                Path(
                    "results/paper/r23/downstream", arch, role, "frames.json"
                ).read_bytes()
            )[1:]
            log = [["", board.receive(sock, board.message(15, addr)).hex()]]
            for tx, rx in ref:
                sock.sendall(bytes.fromhex(tx))
                log.append([tx, board.receive(sock, bytes.fromhex(rx)).hex()])
            assert log[1:] == ref
        else:
            log = board.exercise_role(sock, role, addr)
    size = measure(image, arch)
    return [
        role,
        arch,
        mode,
        *size,
        hashlib.sha256(image.read_bytes()).hexdigest(),
        "PASS",
    ], log


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    os.environ.update(
        CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true", PYTHONDONTWRITEBYTECODE="1"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    traces = {}
    rows = []
    for mode in ["default", "full", "auto", "manual"]:
        for role in (
            catalog.ROLES if mode == "default" else ["edge", "sampler", "lifecycle"]
        ):
            for arch in catalog.TARGETS:
                print("BEGIN", role, arch, mode, flush=True)
                row, log = run(role, arch, mode)
                print(row, flush=True)
                rows.append(row)
                traces[f"{role}/{arch}/{mode}"] = log
    assert len(rows) == 34
    with (OUT / "baseline.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "role arch mode flash_or_filesz static_or_memsz kernel_peak max_user_peak sha256 replay".split()
        )
        w.writerows(rows)
    (OUT / "traces.json").write_text(json.dumps(traces, indent=2) + "\n", newline="\n")
