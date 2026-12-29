"""Host refusal probes plus the ARM linker budget. Run after check.mjs."""
from pathlib import Path
import hashlib
import json
import struct
import subprocess as sp
import tempfile

cases = {
    "blocking_event": ("E0277", "Suspend", """
        fn consumer(p: &mut impl Suspend) { p.block(); }
        fn submit(p: &mut Events<Registry<3>,2,1,true>) { consumer(p); }
    """),
    "wrong_entry": ("E0308", "mismatched types", """
        fn blocking(_: &mut dyn Suspend) -> ! { loop {} }
        const WRONG: Handler = blocking;
    """),
    "unready_main": ("E0080", "missing boot task", """
        const _: [usize;1] = stacks::<_,1,1>(&[Thread{entry:(), stack:512, priority:0, ready:false}]);
    """),
    "invalid_level": ("E0080", "invalid initial priority", """
        const _: [usize;1] = stacks::<_,1,1>(&[Thread{entry:(), stack:512, priority:1, ready:true}]);
    """),
}
report = {"rejected": {}, "arm": {}}
with tempfile.TemporaryDirectory(dir=Path.home(), prefix="tt-p8-") as tmp:
    sp.run(["rustc", "--edition=2021", "--crate-name", "tt_modules", "--crate-type=rlib",
            Path("modules/src/lib.rs").resolve()], cwd=tmp, check=True)
    for key, (code, cause, body) in cases.items():
        p = sp.run(["rustc", "--edition=2021", "--extern", "tt_modules=libtt_modules.rlib",
                    "--crate-type=lib", "--emit=metadata", "-"], cwd=tmp, capture_output=True,
                   text=True, input="use tt_modules::execution::*;\n" + body)
        if not p.returncode or f"error[{code}]" not in p.stderr or cause not in p.stderr:
            raise RuntimeError(key + p.stderr)
        report["rejected"][key] = [code, cause]

target = Path(json.loads(sp.check_output(["cargo", "metadata", "--frozen", "--no-deps",
                                         "--format-version=1"]))["target_directory"])
for r in json.loads(Path("experiments/p8/results.json").read_text()):
    elf = (target / r["target"] / "release" / r["bin"]).read_bytes()
    if hashlib.sha256(elf).hexdigest() != r["sha256"]:
        raise ValueError("rebuild with check.mjs")
    if not r["target"].startswith("thumb"):
        continue
    off, = struct.unpack_from("<I", elf, 32)
    stride, count, strings = struct.unpack_from("<HHH", elf, 46)
    headers = [struct.unpack_from("<10I", elf, off + stride*i) for i in range(count)]
    names = headers[strings][4]
    stacks, = [h for h in headers if elf.startswith(b".stacks\0", names+h[0])]
    room = 0x20001800 - stacks[3] - stacks[5]
    if room < 0 or stacks[5] != {"threads": 5136, "events": 2064}[r["bin"]]:
        raise ValueError(stacks)
    report["arm"][r["bin"]] = dict(stack_section=stacks[5], before_stacks=stacks[3]-0x20000000,
                                    unused_before_msp=room, reserved_msp=2048)
print(json.dumps(report, indent=2))
