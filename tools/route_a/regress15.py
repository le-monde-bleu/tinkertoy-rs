"""R15. Run from the repository root, with the R12 toolchains installed."""

import csv, os, subprocess as sp, sys
from pathlib import Path

options = {f"--r{i}": i for i in range(16, 22)}
if "--r35" in sys.argv:
    sys.argv[sys.argv.index("--r35")] = "--r34"
    os.environ["ROUTE_R35"] = "1"
else:
    os.environ.pop("ROUTE_R35", None)
if "--r34" in sys.argv:
    sys.argv[sys.argv.index("--r34")] = "--r33"
    os.environ["ROUTE_R34"] = "1"
else:
    os.environ.pop("ROUTE_R34", None)
if "--r33" in sys.argv:
    sys.argv[sys.argv.index("--r33")] = "--r32"
    os.environ["ROUTE_R33"] = "1"
else:
    os.environ.pop("ROUTE_R33", None)
if "--r32" in sys.argv:
    sys.argv[sys.argv.index("--r32")] = "--r31"
    os.environ["ROUTE_R32"] = "1"
else:
    os.environ.pop("ROUTE_R32", None)
if "--r31" in sys.argv:
    sys.argv[sys.argv.index("--r31")] = "--r30"
    os.environ["ROUTE_R31"] = "1"
else:
    os.environ.pop("ROUTE_R31", None)
if "--r30" in sys.argv:
    sys.argv[sys.argv.index("--r30")] = "--r28"
    os.environ["ROUTE_R30"] = "1"
else:
    os.environ.pop("ROUTE_R30", None)
if "--r28" in sys.argv:
    sys.argv[sys.argv.index("--r28")] = "--r26"
    os.environ["ROUTE_R28"] = "1"
else:
    os.environ.pop("ROUTE_R28", None)
if "--r26" in sys.argv:
    sys.argv[sys.argv.index("--r26")] = "--r25"
    os.environ["ROUTE_R26"] = "1"
else:
    os.environ.pop("ROUTE_R26", None)
if "--r25" in sys.argv:
    sys.argv[sys.argv.index("--r25")] = "--r24"
    os.environ["ROUTE_R25"] = "1"
else:
    os.environ.pop("ROUTE_R25", None)
if "--r24" in sys.argv:
    sys.argv[sys.argv.index("--r24")] = "--r23"
    os.environ["ROUTE_R24"] = "1"
else:
    os.environ.pop("ROUTE_R24", None)
if "--r23" in sys.argv:
    sys.argv[sys.argv.index("--r23")] = "--r21"
    os.environ["ROUTE_R23"] = "1"
else:
    os.environ.pop("ROUTE_R23", None)
selected = [a for a in sys.argv[1:] if a in options]
if len(selected) > 1:
    raise SystemExit("choose one regression stage")
level = 15
if selected:
    sys.argv.remove(selected[0])
    level = options[selected[0]]
for i in options.values():
    key = f"ROUTE_R{i}"
    if level >= i:
        os.environ[key] = "1"
    else:
        os.environ.pop(key, None)
from stage import R15, OUT

out = R15 if level == 15 else OUT
out.mkdir(exist_ok=True, parents=True)
groups = {
    "baseline": """python tools/route_a/machine.py before --r15
python tools/round12/arm.py --r15-before --write""",
    "images": """python tools/route_a/machine.py after --r15
python tools/round12/arm.py --r15 --write
python tools/route_a/live.py --r15""",
    "routes": """python tools/route_a/run.py
python tools/route_a/compare.py""",
    "arm": """python tools/assembly/run.py
python tools/round12/compare.py
python tools/buddy.py
python tools/acceptance/run.py
python tools/build.py
python tools/build.py --fmt
python tools/build.py --probes
python tools/build.py --stack-exp
python tools/regression.py
python tools/board.py rust 1000
python tools/board.py fmt 1000 gateway
python tools/acceptance/applications.py
python tools/cpp.py --demo --uart
python tools/board.py demo-uart 10
python tools/parity.py --built --demo-uart""",
    "host": """cargo fmt --check
cargo clippy --offline --all-targets -- -D warnings
cargo clippy --offline --target thumbv7m-none-eabi --example lifecycle --example sensor --example actuator --example gateway -- -D warnings
cargo clippy --offline --target thumbv7m-none-eabi --example lifecycle --features transfer-probe -- -D warnings
python tools/route_a/owners.py host --r15
python tools/route_a/owners.py probe --r15
python tools/route_a/transfers.py --r15""",
    "modules": """python tools/route_a/modules15.py
python tools/route_a/board15.py""",
    "extra": """python tools/route_a/contracts15.py
python tools/route_a/cold15.py""",
    "check": """python tools/route_a/boundary.py --r15
python tools/route_a/owners.py compare --r15
python tools/route_a/verify_transfers.py --r15
python tools/route_a/verify15.py""",
}
if level >= 16:
    checks = groups.pop("check")
    groups["history"] = "python tools/route_a/history16.py"
    groups["uart"] = "python tools/route_a/interaction16.py"
    groups["check"] = checks + "\npython tools/route_a/verify16.py"
if level >= 17:
    checks = groups.pop("check")
    groups[
        "sdk"
    ] = """python tools/route_a/develop17.py
python tools/route_a/board17.py
python tools/route_a/matched17.py"""
    groups["check"] = checks + "\npython tools/route_a/verify17.py"
if level >= 18:
    checks = groups.pop("check")
    groups[
        "attribution"
    ] = """python tools/acceptance/run.py --r18
python tools/route_a/history18.py
python tools/route_a/attribute18.py"""
    groups["repeat"] = "python tools/route_a/repeat18.py"
    groups["check"] = checks + "\npython tools/route_a/verify18.py"
if level >= 19:
    checks = groups.pop("check")
    groups["exceptions"] = "python tools/route_a/trace19.py"
    if level >= 20:
        groups["platforms"] = "python tools/route_a/platform20.py"
        groups["extension"] = "python tools/route_a/extension20.py"
        checks += "\npython tools/route_a/platform20.py --check\npython tools/route_a/extension20.py --check"
    if level >= 21:
        groups["model"] = (
            "cargo test --offline --test model21\npython tools/route_a/model21.py"
        )
        checks += "\npython tools/route_a/model21.py --check"
    groups["delivery"] = "python tools/route_a/deliver19.py"
    groups["check"] = checks + "\npython tools/route_a/deliver19.py --check"
for group in sys.argv[1:] or groups:
    with (out / (group + "-run.csv")).open("w", newline="") as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(["command", "exit"])
        for i, cmd in enumerate(groups[group].splitlines()):
            env = os.environ.copy()
            if group == "routes":
                env["ROUTE_RESULTS"] = str(out / ["identity", "routing"][i])
            print(cmd, flush=True)
            r = sp.run(cmd.split(), env=env)
            wr.writerow([cmd, r.returncode])
            f.flush()
            r.check_returncode()
