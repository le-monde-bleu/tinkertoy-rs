"""Paired archives for R16 and R17. Older stages retain their original selectors."""
import os
from pathlib import Path

R15 = Path("results/2026-12-22-modules")
R16 = Path("results/2026-12-22-interaction")
R17 = Path("results/2026-12-22-developer")
if os.getenv("ROUTE_R17"):
    OUT, PRIOR, BASE = R17, R16, "f82b06e2f1080eaa5eb785d2bb4f09988b988a29"
else:
    OUT, PRIOR, BASE = R16, R15, "4b5c5ac7cea6c93f26a202a4402544eceb6e86fa"
