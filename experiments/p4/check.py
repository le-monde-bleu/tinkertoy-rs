"""P4 offline measurement only. Run from the workspace root."""
import json
from pathlib import Path
import shutil
import struct
import subprocess as sp
import tempfile


def layout(obj):
    data = obj.read_bytes()
    if data[:6] != b"\x7fELF\x01\x01":
        raise ValueError("expected little-endian ELF32")
    off, = struct.unpack_from("<I", data, 32)
    stride, count, names = struct.unpack_from("<HHH", data, 46)
    headers = [struct.unpack_from("<10I", data, off + i * stride) for i in range(count)]

    def section(h):
        return data[h[4]:h[4] + h[5]]

    strings = section(headers[names])
    table, = [section(h) for h in headers if h[1] == 1 and
              b"P4_LAYOUT" in strings[h[0]:].split(b"\0", 1)[0]]
    keys = ("minimal", "priority", "reply", "attributes", "packed", "local")
    return dict(zip(keys, struct.iter_unpack("<5I", table), strict=True))


results = {"rustc": sp.check_output(["rustc", "-V"], text=True).strip(),
           "bytes": ["size", "align", "array4", "option", "controller4"],
           "negative": {}}
cases = {
    "missing_priority": ("Priority", "fn needs<T:Priority>(){} needs::<Task<Dedicated>>();"),
    "permanent": ("Retirable", "fn needs<T:Retirable>(){} needs::<Task<Dedicated,Packed>>();"),
    "shared_reply": ("Compatible", "let _ = Task::new(Shared{handler:1}, (), Reply::default());"),
}
with tempfile.TemporaryDirectory(dir=Path.home(), prefix="tt-p4-") as work:
    root = Path(work)
    shutil.copy("experiments/p4/records.rs", root)
    for target in ("host", "thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
        cc = ["rustc", "--edition=2021"]
        if target != "host":
            cc.extend(["--target", target])
        sp.run(cc + ["--crate-name", "tt_modules", "--crate-type=rlib",
                     Path("modules/src/lib.rs").resolve()], cwd=root, check=True)
        cc += ["--extern", "tt_modules=libtt_modules.rlib"]
        if target != "host":
            sp.run(cc + ["--crate-type=lib", "--emit=obj", "records.rs", "-o", "layout.o"],
                   cwd=root, check=True)
            results[target] = layout(root / "layout.o")
            continue
        sp.run(cc + ["--test", "records.rs", "-o", "records.exe"], cwd=root, check=True)
        sp.run([root / "records.exe"], cwd=root, check=True, stdout=sp.PIPE)
        results["host_replacements"] = ["attributes", "packed", "local"]
        for key, (bound, body) in cases.items():
            code = "use tt_modules::task::*; fn check(){" + body + "}"
            p = sp.run(cc + ["--crate-type=lib", "--emit=metadata", "-"], cwd=root,
                       input=code, text=True, stderr=sp.PIPE)
            if not p.returncode or "error[E0277]" not in p.stderr or bound not in p.stderr:
                raise RuntimeError(key + p.stderr)
            results["negative"][key] = "E0277 " + bound
print(json.dumps(results, indent=2))
