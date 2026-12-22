"""Replay the P6 experiment without changing its archive."""
import sys
from pathlib import Path
import p6_matrix as matrix

matrix.ROOT = Path("results/architecture-p7/matrix")
import p6_report

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if sys.argv[1:] == ["build"]:
        matrix.builds(False)
        matrix.builds(True)
        matrix.reject()
        matrix.run(matrix.profiles)
        matrix.trace(matrix.profiles)
        p6_report.verify(True)
    elif sys.argv[1:] == ["check"]:
        p6_report.verify(False)
    else:
        raise SystemExit("build or check")
