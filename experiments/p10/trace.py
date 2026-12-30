"""Replay the ARM P9 streams, unmodified ELF, instruction-level SP trace."""

import gzip, hashlib, json, socket, subprocess as sp, sys, time, shutil
from pathlib import Path as P

root = P(sys.argv[1]).resolve()
out = root / "out"
deps = P("../tinkertoy-rs-open/target").resolve()
sys.path[:0] = ["experiments/tools", str(deps.parent / ".emu")]
import measure as m, active_report as ar
from board import receive

qemu = next(deps.glob("xpack-qemu-*/bin/qemu-system-arm.exe"))
dll = root / "meter.dll"
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
pins = json.loads(P("experiments/p1/baseline.json").read_bytes())["n30"][
    "historical_tools"
]
assert sha(qemu) == pins["target/xpack-qemu-arm-9.2.4-1/bin/qemu-system-arm.exe"]
sp.run(
    [
        "rustc",
        "--edition=2021",
        "--crate-type",
        "cdylib",
        "-Cpanic=abort",
        "-O",
        "experiments/tools/trace_sp.rs",
        "-o",
        dll,
    ],
    check=True,
)


def run(row):
    role = row["role"]
    v = row["variant"]
    target = row["target"]
    image = (
        root / "target" / target / "release" / role
        if v == "p9"
        else (
            root / "target" / ("p9-" + role) / target / "release/node"
            if v == "n30"
            else root / "results/2026-12-18-acceptance/accept-apps" / v
        )
    )
    assert sha(image) == row["sha256"]
    key = ("cpp" if v.startswith("cpp") else v) + "-" + role
    dest = out / (key + ".json")
    if (
        dest.exists()
        and json.loads(dest.read_bytes())["meta"]["sha256"] == row["sha256"]
    ):
        return
    _, _, kernel, users = m.layout(image)
    regions = {str(i): [m.BASE + a, b - a] for i, (a, b) in enumerate(users)}
    regions["irq"] = [m.BASE + kernel[0], kernel[1] - kernel[0]]
    with image.open("rb") as stream:
        saves = [
            s["sh_addr"] + s.data().index(bytes.fromhex("20e9f00f"))
            for s in m.ELFFile(stream).iter_sections()
            if s["sh_flags"] & 4 and bytes.fromhex("20e9f00f") in s.data()
        ]
    (save,) = saves
    print(key, regions, save, flush=True)
    work = root / "trace"
    work.mkdir(exist_ok=True)
    shutil.copyfile(dll, work / "sp.dll")
    shutil.copyfile(image, work / "test.elf")
    args = [
        "-M",
        "lm3s811evb",
        "-display",
        "none",
        "-monitor",
        "none",
        "-serial",
        "null",
    ]
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(12)
        args += [
            "-serial",
            "tcp:127.0.0.1:" + str(listener.getsockname()[1]),
            "-kernel",
            "test.elf",
            "-qmp",
            "stdio",
            "-plugin",
            f"./sp.dll,out=changes.bin,save={save}",
            "-icount",
            "shift=8,sleep=off" if role != "gateway" else "shift=5,sleep=off",
        ]
        if v.startswith("cpp"):
            (work / "a5").write_bytes(b"\xa5" * (8192 - kernel[0]))
            args += ["-device", f"loader,file=a5,addr={m.BASE+kernel[0]},force-raw=on"]
        with sp.Popen([qemu, *args], cwd=work, stdin=sp.PIPE, stdout=sp.PIPE) as proc:
            try:
                with listener.accept()[0] as sock:
                    sock.settimeout(60)
                    cmd = m.connect_qmp(proc)
                    rx = bytes.fromhex(row["rx"])

                    def take(n):
                        nonlocal rx
                        receive(sock, rx[:n])
                        rx = rx[n:]

                    if role == "gateway":
                        time.sleep(0.4)
                    else:
                        take(16 if role == "monitor" else 8)
                    for j, (h, k) in enumerate(zip(row["tx"], row["fragments"])):
                        b = bytes.fromhex(h)
                        sock.sendall(b[:k])
                        time.sleep(0.012)
                        sock.sendall(b[k:])
                        if role == "actuator" and (b[2] == 4 or b[2] == 5 and j != 17):
                            time.sleep(0.03)
                        else:
                            take(54 if role == "gateway" else 8)
                    assert not rx
                    time.sleep(0.05)
                    cmd("stop")
                    cmd("pmemsave", val=m.BASE, size=8192, filename="end.ram")
                    proc.stdin.write(b'{"execute":"quit"}\n')
                    proc.stdin.flush()
                    assert proc.wait(timeout=10) == 0
            finally:
                if proc.poll() is None:
                    proc.kill()
    raw = (work / "changes.bin").read_bytes()
    meta = dict(
        source=sha(P("experiments/tools/trace_sp.rs")),
        plugin=sha(dll),
        system=v,
        role=role,
        save=save,
        stacks=regions,
        records=len(raw) // 32,
        instructions=int.from_bytes(raw[-8:], "little"),
        sha256=sha(image),
    )
    result = ar.replay(meta, raw)
    ram = (work / "end.ram").read_bytes()
    water = [len(ram[a:b].lstrip(b"\xa5")) for a, b in [kernel, *users]]
    print(key, water, result["joint"], len(raw), flush=True)
    (out / (key + ".gz")).write_bytes(gzip.compress(raw, mtime=0))
    dest.write_text(
        json.dumps(dict(meta=meta, water=water, active=result), indent=2) + "\n"
    )


for r in json.loads((out / "p9.json").read_bytes())["results"]:
    if r["target"].startswith("thumb"):
        run(r)
