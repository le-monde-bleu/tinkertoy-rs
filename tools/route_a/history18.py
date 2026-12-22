"""Differential replay plus serial exhaustion, independent of board timing."""

import subprocess as sp
from attribute18 import SRC, WORK, OUT, compile_lib

WORK.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True, parents=True)
lib = WORK / "libhost.rlib"
flags = ["rustc", "--edition=2021", "-O", "-Dwarnings"]
compile_lib(WORK.parent.parent, flags, lib)
exe = WORK / "history.exe"
sp.run(
    flags + ["--extern", f"tinkertoy_rs={lib}", SRC / "history.rs", "-o", exe],
    check=True,
)
(OUT / "history.csv").write_bytes(sp.check_output([exe]))
