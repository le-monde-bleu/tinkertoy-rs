"""Paired archives for R16 through R19. Older stages retain their original selectors."""

import os
from pathlib import Path

R15 = Path("results/2026-12-22-modules")
R16 = Path("results/2026-12-22-interaction")
R17 = Path("results/2026-12-22-developer")
R18 = Path("results/2026-12-22-attribution")
R19 = Path("results/2026-12-22-delivery")
R20 = Path("results/route-a-architecture")
R21 = (
    Path("results/paper/r23/regression")
    if os.getenv("ROUTE_R23")
    else Path("results/route-a-model")
)
if os.getenv("ROUTE_R35"):
    R21 = Path("results/paper/r35/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r34/regression"),
        "4d0539374e98483d898c76b872558e8a24eed9ba",
    )
elif os.getenv("ROUTE_R34"):
    R21 = Path("results/paper/r34/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r33/regression"),
        "a9ea7fa807763f873c3eae5b2570d4509fa9b698",
    )
elif os.getenv("ROUTE_R33"):
    R21 = Path("results/paper/r33/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r32/regression"),
        "7f14c2566b65b15671bc8fe0e7f1290ef7616454",
    )
elif os.getenv("ROUTE_R32"):
    R21 = Path("results/paper/r32/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r31/regression"),
        "cc8116f4e1e46b9cd3832c8e7ec1a9d792e18958",
    )
elif os.getenv("ROUTE_R31"):
    R21 = Path("results/paper/r31/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r30/regression"),
        "1eab50b6b0d0160360d86e06da9e93b39877c8d2",
    )
elif os.getenv("ROUTE_R30"):
    R21 = Path("results/paper/r30/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r28/regression"),
        "f6d781f1f1552122b48c558978fe21cd7e596d28",
    )
elif os.getenv("ROUTE_R28"):
    R21 = Path("results/paper/r28/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r26/regression"),
        "45f1366e8fc5bc32f7268aefb17d2c3eb6319b58",
    )
elif os.getenv("ROUTE_R26"):
    R21 = Path("results/paper/r26/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r25/regression"),
        "e84dabaf85844590557836a9d4ded6a49cf4bb7a",
    )
elif os.getenv("ROUTE_R25"):
    R21 = Path("results/paper/r25/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r24/regression"),
        "0e76bee80ff2e419a80061b197f55780bde128d4",
    )
elif os.getenv("ROUTE_R24"):
    R21 = Path("results/paper/r24/regression")
    OUT, PRIOR, BASE = (
        R21,
        Path("results/paper/r23/regression"),
        "37fbfad6d7435d1f60b7ce8033cf783ea259e98a",
    )
elif os.getenv("ROUTE_R23"):
    OUT, PRIOR, BASE = (
        R21,
        Path("results/route-a-model"),
        "ef645dff974a261ffebd4b4f73d7a93f4afbb088",
    )
elif os.getenv("ROUTE_R21"):
    OUT, PRIOR, BASE = R21, R20, "49097d22a5f4789f5306d4e77e1b1578316e5348"
elif os.getenv("ROUTE_R20"):
    OUT, PRIOR, BASE = R20, R19, "42d8a695bdc4b6ababe2c19547e84f0f19a05b09"
elif os.getenv("ROUTE_R19"):
    OUT, PRIOR, BASE = R19, R18, "ebb4d865347d8163c8aa159064131ad084471675"
elif os.getenv("ROUTE_R18"):
    OUT, PRIOR, BASE = R18, R17, "3164739ac09338625a23145b4a7ac8b57a9c7c7a"
elif os.getenv("ROUTE_R17"):
    OUT, PRIOR, BASE = R17, R16, "f82b06e2f1080eaa5eb785d2bb4f09988b988a29"
else:
    OUT, PRIOR, BASE = R16, R15, "4b5c5ac7cea6c93f26a202a4402544eceb6e86fa"

# Direct script entry points default to their first supported archive.
SDK_STAGE = (
    21
    if OUT == R21
    else 20 if OUT == R20 else 19 if OUT == R19 else 18 if OUT == R18 else 17
)
SDK_ROOT, SDK_PRIOR = {
    21: (R21, PRIOR if OUT == R21 else R20),
    17: (R17, R16),
    18: (R18, R17),
    20: (R20, R19),
    19: (R19, R18),
}[SDK_STAGE]
ATTR_ROOT = R21 if OUT == R21 else R20 if OUT == R20 else R19 if OUT == R19 else R18


def expected_event_ram(row):
    """R32 acceptance budget for the aligned ARM event-domain ledger."""
    if os.getenv("ROUTE_R32") and row.get("wire") in {
        role + ">svc>app" + suffix
        for role in ("monitor", "actuator")
        for suffix in ("", "+editor", "+admin")
    }:
        return 16
    return 0


def irq_event_ram(row):
    # A one-byte dispatcher gate moves these event images to the next
    # eight-byte BSS boundary. R33 already includes the R32 ledger.
    return 8 if Path("src/foundation/irq.rs").exists() and expected_event_ram(row) else 0
