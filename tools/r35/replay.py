"""Reuse R34 assembly experiments without changing its archive."""

from pathlib import Path
import sys

sys.path.insert(0, "tools/r34")
import matrix34, policy34, ablate34

for driver in (matrix34, policy34, ablate34):
    driver.ROOT = Path("results/paper/r35")

if __name__ == "__main__":
    assert __debug__
    record = "--record" in sys.argv
    if "audit" in sys.argv:
        for fn in (
            policy34.provenance,
            policy34.audit,
            policy34.dependency_matrix,
            ablate34.run,
        ):
            fn(record)
    for arch in ("arm", "ia32"):
        if arch in sys.argv:
            for fn in (matrix34.history, matrix34.compare):
                fn(arch, record)
