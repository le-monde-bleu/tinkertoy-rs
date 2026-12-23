import sys
from pathlib import Path

sys.path.insert(0, "tools/r33")
import evidence33 as evidence

evidence.root = Path("results/paper/r35")
if __name__ == "__main__":
    assert __debug__
    evidence.run(True, False)
    evidence.compile_fail()
