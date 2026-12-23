"""Re-run R31 ablations in a separate output directory."""

import sys
from pathlib import Path

sys.path.insert(0, "tools/r31")
import faults, bench

bench.ROOT = Path("target/probes36")
faults.run()
