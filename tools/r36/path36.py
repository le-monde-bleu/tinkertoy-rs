"""Confirm IA-32 path-length contribution with unchanged Rust sources and flags."""

from pathlib import Path
import sys, secrets
from contextlib import contextmanager
from unittest.mock import patch

sys.path.insert(0, "tools/r35")
import run35


@contextmanager
def short(dir):
    assert dir == "target"
    # Default Python temporary name has 11 ASCII characters.
    d = Path(dir) / secrets.token_hex(4)[:7]
    d.mkdir()
    yield d


if __name__ == "__main__":
    run35.s.m.OUT = Path("target/probes36/short")
    with patch.object(run35.s.tempfile, "TemporaryDirectory", short):
        for c in "QE":
            run35.s.build(c, "ia32")
