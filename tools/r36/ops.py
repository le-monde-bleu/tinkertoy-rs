"""Recount frame handling and verify isolated queue probes from archived ELFs."""

from pathlib import Path
import json
from unittest.mock import patch
from probe import frames35, u, queues, table


def services(root, dst, record):
    runs = json.loads((root / "frames.json").read_bytes())["runs"]
    rows = []
    orig = u.Uc

    def counted(*args, **kwargs):
        cpu = orig(*args, **kwargs)
        start = cpu.emu_start
        n = [0]

        def tick(*_):
            n[0] += 1

        cpu.hook_add(u.UC_HOOK_CODE, tick)

        def call(*args, **kwargs):
            n[0] = 0
            start(*args, **kwargs)
            counts.append(n[0])

        cpu.emu_start = call
        return cpu

    def folder(path):
        assert path == "results/paper/r35/comparison"
        return root / "comparison"

    with patch.object(u, "Uc", counted), patch.object(frames35, "Path", folder):
        for run in runs:
            counts = []
            arch = run["arch"]
            config, mode = run["case"].split("/")
            actual = frames35.replay(arch, run["case"])
            assert run == actual
            codes = (
                ["create", "block", "reclaim"]
                if config == "kill"
                else ["create", "reclaim"]
            )
            assert len(counts) == 1 + 6 * len(codes)
            for i, v in enumerate(counts[1:]):
                rows.append(
                    [arch, config, mode, i // len(codes), codes[i % len(codes)], v]
                )
    table(
        dst / "services.csv", "arch system mode iteration op instructions", rows, record
    )


if __name__ == "__main__":
    assert __debug__
    services(Path("results/paper/r35"), Path("target/probes36"), True)
