"""Run the same client with both complete assemblies on ARM."""

import json, shutil, sys, os, tempfile, subprocess as sp
from pathlib import Path
from modules15 import OUT, SRC, FLAGS, assembly, build, names

sys.path.insert(0, "tools")
from board import device, receive, message
from measure import report, layout, BASE

with tempfile.TemporaryDirectory(dir="target") as tmp:
    root = Path(tmp)
    flags = build(FLAGS, root / "arm")
    for switch, name in enumerate(["builtin", "external"]):
        folder = "r15-" + name
        target = Path("target") / folder
        target.mkdir(exist_ok=True)
        config = target / "assembly.rs"
        config.write_text(assembly([switch] * 5, 2, 2))
        image = target / "monitor.elf"
        args = flags + [SRC / "live.rs", "-Clto", "-Clink-arg=-Tboard.ld", "-o", image]
        if switch:
            for lib in names:
                args += ["--extern", f"{lib}={root/'arm'/('lib'+lib+'.rlib')}"]
        sp.run(args, env=dict(os.environ, ASSEMBLY=str(config.resolve())), check=True)
        marker = b"R15 PASS\n"
        with device(folder, "monitor") as sock:
            header = message(0, BASE + layout(image)[3][0][0])
            receive(sock, header + marker)
        stats = report(image)
        assert 0 < stats["kernel"] < 2048 and 0 < max(stats["users"]) < 1024
        dest = OUT / name
        dest.mkdir(exist_ok=True)
        for f in [image, image.with_suffix(".ram"), config]:
            shutil.copyfile(f, dest / f.name)
        (dest / "report.json").write_text(json.dumps(stats, indent=2) + "\n")
        (dest / "uart.txt").write_bytes(marker)
        (dest / "uart.bin").write_bytes(header + marker)
        print(name, stats)
