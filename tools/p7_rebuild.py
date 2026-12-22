"""Run inside the disposable P7 checkout prepared by p7_clean.py."""
import subprocess as sp
import sys
from pathlib import Path

from p7_clean import REV, inputs

COMMANDS = """cargo fmt --all --check
cargo clippy --workspace --all-targets --all-features --offline --locked -- -D warnings
cargo test --workspace --offline --locked
cargo test --workspace --offline --locked --features alloc
cargo test --workspace --offline --locked --all-features
cargo test --offline --locked --features fmt-http
python tools/p1_workspace.py
python tools/p3_client.py
python tools/assembly/run.py
python tools/round12/compare.py
python tools/acceptance/run.py
python tools/checks/negative.py
python tools/checks/wire.py
python tools/cpp.py --uart
python tools/cpp.py --uart --resume-idle
python tools/cpp.py --demo --uart --resume-idle
python tools/cpp.py --eval
python tools/cpp.py --demo
python tools/build.py
python tools/build.py --fmt
python tools/build.py --stack-exp
python tools/build.py --probes
python tools/round12/arm.py --p7 --write
python tools/round12/arm.py --p7 --offline
python tools/ia32.py
python tools/reproduce.py --offline --corrected --built
python tools/acceptance/applications.py
python tools/board.py demo-corrected 10
python tools/probes.py
python tools/console.py --test
python tools/board.py rust 1000
python tools/board.py fmt 1000 gateway
python tools/rtos_build.py
python tools/p7_controls.py
python tools/ports.py
cargo fmt --check --manifest-path extensions/compact/Cargo.toml
cargo test --offline --locked --manifest-path extensions/compact/Cargo.toml
cargo clippy --manifest-path extensions/compact/Cargo.toml --all-targets --offline --locked -- -D warnings
python tools/p5_negative.py
python tools/p4_isolated.py
python tools/system_build.py --lint
python tools/p7_variants.py build
python tools/p7_matrix.py build
python tools/p7_matrix.py check
cargo fmt --manifest-path extensions/developer/Cargo.toml --all --check
cargo clippy --manifest-path extensions/developer/Cargo.toml --workspace --all-targets --offline --locked -- -D warnings
cargo test --manifest-path extensions/developer/Cargo.toml --workspace --offline --locked
python tools/p7_client.py capture
python tools/p4_isolated.py --thermal
python tools/p7_client.py check
python tools/unsafe_audit.py --write
python tools/audit/run.py --write --host
python tools/unsafe_audit.py
python tools/audit/run.py --host
python tools/acceptance/verify.py
python tools/verify_ports.py
python tools/verify_archive.py
python tools/verify_archive.py 2026-12-18-ia32
python tools/ia32_metrics.py
python tools/p7.py baseline
python tools/p1.py baseline
python tools/p7.py capture
python tools/p7_variants.py capture
python tools/p7.py check
python tools/p7_variants.py check""".splitlines()


def main():
    if not __debug__ or sp.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != REV:
        raise SystemExit("prepare a fresh P6 checkout with tools/p7_clean.py first")
    if any(Path(p).exists() for p in ("target/systems", "target/rust", "target/p1-base",
                                      "target/ia32/kernel.elf", "results/architecture-p7")):
        raise SystemExit("expected a fresh checkout")
    changed = sp.check_output(["git", "diff", "HEAD", "--name-only"], text=True).splitlines()
    assert set(changed) <= {p.as_posix() for p in inputs()}
    for line in COMMANDS:
        print(line, flush=True)
        cmd = line.split()
        if cmd[0] == "python":
            cmd[0] = sys.executable
        sp.run(cmd, check=True)


if __name__ == "__main__":
    main()
