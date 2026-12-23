"""Recreate independent variants from the R27 commit without changing the checkout."""

import csv, io, sys, subprocess as sp, zipfile, tempfile, shutil, re, json, os
from pathlib import Path

sys.path.insert(0, "tools/paper")
import edge24 as e
import build26 as b

PIN = "45f1366e8fc5bc32f7268aefb17d2c3eb6319b58"
ROOT = Path("results/paper/r28")
CTRL = Path("components/control/src/lib.rs")
TICKET = Path("src/contracts/tickets.rs")
TRANSFER = Path("src/contracts/transfer.rs")


def sub(s, a, z):
    assert s.count(a) == 1, a
    return s.replace(a, z)


ENTRY = Path("platforms/shared/edge.rs")
CASES = [
    "base",
    "nz",
    "enum",
    "pair",
    "nz-enum",
    "nz-pair",
    "enum-pair",
    "nz-enum-pair",
    "nz-enum-pair-dedup",
]
FACTORS = ROOT / "factor"


def change(root, opts):
    # Mix only the three specified changes into an export of the pinned tree.
    if "nz" in opts:
        shutil.copyfile(TICKET, root / TICKET)
    p = root / CTRL
    old = p.read_text()
    current = CTRL.read_text()
    marker = "impl<'a, Q: Transport<Ticket>> WithQueue<'a, 2, Q>"
    prefix, impl = current.split(marker)
    body = prefix if "enum" in opts else old
    if "pair" in opts:
        body += marker + impl
        shutil.copyfile(ENTRY, root / ENTRY)
    p.write_text(body, newline="\n")
    if "dedup" in opts:
        p = root / TICKET
        s = sub(
            p.read_text(),
            "    pub fn cancel",
            """    pub(crate) fn current(&self) -> Option<Ticket> {
        if !self.pending {return None;}
        Some(Ticket{domain:self.domain,serial:core::num::NonZeroU32::new(self.serial)?})
    }
    pub fn cancel""",
        )
        p.write_text(s, newline="\n")
        p = root / TRANSFER
        s = sub(p.read_text(), "struct Pending {\n    id: Ticket,", "struct Pending {")
        s = sub(s, "            id,\n            waiting:", "            waiting:")
        s = sub(s, "self.active.as_ref().map(|p| p.id)", "self.ids.current()")
        s = sub(s, "P::record(p.id)", "P::record(self.ids.current().unwrap())")
        s = sub(s, "P::matches(n, p.id)", "P::matches(n, self.ids.current().unwrap())")
        s = sub(
            s,
            ".filter(|p| p.emitted).map(|p| p.id)",
            ".filter(|p| p.emitted).and_then(|_| self.ids.current())",
        )
        p.write_text(s, newline="\n")


def fw(tmp):
    root = Path(tmp) / "fw"
    with zipfile.ZipFile(
        io.BytesIO(
            sp.check_output(
                [
                    "git",
                    "archive",
                    "--format=zip",
                    PIN,
                    "src",
                    "components/control",
                    "sdk",
                    "platforms",
                    "apps/edge",
                    "Cargo.toml",
                    "Cargo.lock",
                    "board.ld",
                ]
            )
        )
    ) as z:
        z.extractall(root)
    app = root.parent / "app"
    sp.run([sys.executable, root / "sdk/compose.py", "new", "edge", app], check=True)
    shutil.rmtree(root / "apps")
    return root, app


def asm(p):
    txt = (
        sp.check_output([b.ARM / "arm-none-eabi-objdump.exe", "-Cd", p])
        .decode()
        .replace("\r", "")
    )
    fn = txt.split("::common::run>:\n")[1].split("\n\n")[0]
    syms = (
        sp.check_output([b.ARM / "arm-none-eabi-nm.exe", "-S", "-C", p])
        .decode()
        .replace("\r", "")
    )
    size = lambda pattern: sum(
        int(m, 16)
        for m in re.findall("(?m)^[0-9a-f]+ ([0-9a-f]+) [tT] " + pattern + "$", syms)
    )
    frame = int(re.search(r"sub(?:\.w)?\s+sp, (?:sp, )?#(\d+)", fn)[1]) + 4 * len(
        re.search(r"push(?:\.w)?\s+\{([^}]+)", fn)[1].split(",")
    )
    return [size(".*::common::run"), frame, size(".*memcpy.*"), size(".*")], fn


def build(name, out):
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir="target") as t:
        root, app = fw(t)
        change(root, name.split("-"))
        image = out / "monitor.elf"
        sp.run(
            [sys.executable, root / "sdk/compose.py", "build", app, "-o", image],
            check=True,
        )
        shutil.copyfile(app / "system.toml", out / "system.toml")
        print("BUILT", name, asm(image)[0], flush=True)


def capture():
    import measure26 as m, active_trace

    m.OUT = FACTORS
    m.WORK = Path("target/factors28")
    active_trace.ROOT = m.WORK
    active_trace.DLL = m.WORK / "sp.dll"
    active_trace.build()
    for i in range(3):
        for case in CASES[i * 3 :] + CASES[: i * 3]:
            m.sample("arm", case, i, "trace")


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:] == ["trace"]:
        capture()
    else:
        for case in sys.argv[1:] or CASES:
            assert case in CASES
            build(case, FACTORS / "arm" / case)
