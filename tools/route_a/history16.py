"""Independent long histories for the two concurrent tagged assemblies."""

import subprocess as sp, tempfile
from pathlib import Path
from transfers import HOST, compile_lib
from interaction16 import OUT

with tempfile.TemporaryDirectory(dir="target") as tmp:
    lib = Path(tmp) / "libtinkertoy_rs.rlib"
    compile_lib(Path("."), HOST, lib)
    exe = Path(tmp) / "history.exe"
    sp.run(
        HOST
        + [
            "-Dwarnings",
            "--extern",
            f"tinkertoy_rs={lib}",
            "tools/route_a/interaction/history.rs",
            "-o",
            exe,
        ],
        check=True,
    )
    text = sp.check_output([exe], text=True)
    print(text)
    (OUT.parent / "shared-history.csv").write_text(text, newline="\n")
