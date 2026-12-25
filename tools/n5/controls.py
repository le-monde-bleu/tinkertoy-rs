"""Run the frozen R31 protocol oracle against Q, T and the actual Edge controller.
Only disposable host copies are adapted. No firmware generation."""

import sys, shutil, subprocess as sp, tempfile, json
from pathlib import Path

sys.path.insert(0, "tools/r31")
from run31 import copy


def control(work, case):
    dst = copy(work, case)
    shutil.copytree(
        "src",
        work / "src",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("target", "Cargo.lock"),
    )
    shutil.copyfile("Cargo.toml", work / "Cargo.toml")
    staging = work / "systems/staging"
    shutil.copytree(
        "systems/staging",
        staging,
        ignore=shutil.ignore_patterns("target", "Cargo.lock"),
    )
    with (dst / "Cargo.toml").open("a") as f:
        f.write(
            '\ntinkertoy-rs={path="../.."}\nbackend={package="native-staging",path="../../systems/staging"}\n'
        )
    src = (
        Path("tools/r31/oracle.rs")
        .read_text()
        .replace("use iot_pool::Bitmap;", "use backend::Storage;")
        .replace("Bitmap<2>", "Storage")
    )
    if case == "E":
        src = src.replace("type Key = u16;", "type Key=tt_contracts::identity::Ticket;")
        src = src.replace(
            "[1, 2]",
            "let mut domain=tt_contracts::identity::Requests::<10>::new().unwrap();let a=domain.begin().unwrap();assert!(domain.cancel());[a,domain.begin().unwrap()]",
        )
    src = src.replace(
        "fn main() {",
        Path("tools/n5/steps.rs").read_text() + "\nfn main() { witness();",
    )
    (dst / "src/main.rs").write_text(src)
    sp.run(["cargo", "build", "--release", "--offline"], cwd=dst, check=True)
    commands = [
        (k, unit)
        for k in ("00", "01", "10", "11")
        for unit in ("protocol", "fifo", "pool", "exhaustion", "handoff")
    ]
    result = sp.check_output(
        [str((dst / "target/release/tt-control").resolve())],
        input="".join(f"{k} {u}\n" for k, u in commands),
        text=True,
    )
    rows = result.splitlines()
    witness = [r for r in rows if r.startswith("@")]
    counts = {}
    for (k, u), row in zip(commands, rows[len(witness) :], strict=True):
        key, count, _ = row.split()
        assert k == key
        counts[k + "/" + u] = int(count)
    return dict(steps=witness, checks=counts)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    logs = {}
    for c in "QTE":
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            logs[c] = control(Path(tmp), c)
            print(c, len(logs[c]["steps"]), flush=True)
    assert logs["Q"] == logs["T"] == logs["E"]
    Path("target/n5/controls.json").write_text(
        json.dumps(logs, indent=2) + "\n", newline="\n"
    )
