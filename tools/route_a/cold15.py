"""Three fresh QEMU processes per firmware, one warm-up per process."""

import csv, json, statistics, sys
from pathlib import Path
from modules15 import OUT

sys.path.insert(0, "tools")
from board import gateway

with (OUT / "cold.csv").open("w", newline="") as fp:
    writer = csv.writer(fp, lineterminator="\n")
    writer.writerow(
        "round,version,requests,min_ms,max_ms,median_ms,mean_ms,sd_ms".split(",")
    )
    for n in range(1, 4):
        for fw in ["cpp-uart", "rust", "fmt"]:
            gateway(fw, 1000)
            t = json.loads(Path("target", fw, "times.json").read_bytes())
            assert len(t) == 1000
            writer.writerow(
                [
                    n,
                    fw,
                    len(t),
                    min(t),
                    max(t),
                    statistics.median(t),
                    statistics.mean(t),
                    statistics.pstdev(t),
                ]
            )
            fp.flush()
