"""Use a private, example-free development kit installed by tools/n15/install.ps1."""

import sys, shutil, subprocess, json, hashlib
from pathlib import Path as P

sys.path.insert(0, "tools/n18")
import station as board

board.out = P("results/open-assembly/n21/stations")

lab = P(sys.argv[1]).resolve()
kit = lab / "kit"
assert not (kit / "examples").exists() and not (kit / ".git").exists()


def files():
    return {
        p.relative_to(kit).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in kit.rglob("*")
        if p.is_file()
    }


before = files()
irq = "--irq" in sys.argv
client = lab / ("interrupt" if irq else "periodic")
(client / "application/src").mkdir(exist_ok=True, parents=True)
shutil.copytree(board.source / ".cargo", client / ".cargo", dirs_exist_ok=True)
shutil.copyfile(
    "examples/n18/timed.rs" if irq else "examples/n17/timed.rs",
    client / "application/src/lib.rs",
)
for f in ["Cargo.toml", "application/Cargo.toml"]:
    s = (board.source / f).read_text().split("[features]")[0]
    if f == "Cargo.toml":
        s = s.replace("../../..", "../kit").replace(
            'name = "station"', 'name = "periodic" ', 1
        )
        s += '[features]\nirq=[]\nfive=[]\nseven=["application/seven"]\n[profile.release]\nopt-level="s"\nlto=true\ncodegen-units=1\npanic="abort"\n'
    else:
        s = s.replace("../../../../", "../../kit/") + "[features]\nseven=[]\n"
    (client / f).write_text(s, newline="\n")
subprocess.run(["cargo", "generate-lockfile", "--offline"], cwd=client, check=True)
for a in ["arm", "ia32"]:
    for case in ["irq"] if irq else ["five", "seven"]:
        record = board.run(a, case, client)
        (board.out / f"{a}-{case}.json").write_text(
            json.dumps(record, indent=2) + "\n", newline="\n"
        )
        print(a, case, record["serial"], flush=True)
assert files() == before
(board.out / "kit.json").write_text(
    json.dumps(before, sort_keys=True, indent=2) + "\n", newline="\n"
)
