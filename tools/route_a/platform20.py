"""Exercise SDK packages on both machines and replay their common service contract."""

import csv, hashlib, json, socket, struct, subprocess as sp, sys, tempfile, shutil
from contextlib import contextmanager
from pathlib import Path
from stage import R20, R21, OUT as STAGE
from interaction16 import exercise, device, receive, message, layout, BASE, report
from board import request, response
from measure import ELFFile
from verify16 import Replay
from catalog import plan, SCHEMA

OUT = (R21 if STAGE == R21 else R20) / "platforms"
CASES = (
    "pipeline",
    "pipeline-builtin",
    "sampler",
    "monitor",
    "actuator",
    "gateway",
    "monitor-replace",
    "actuator-fixed",
    "gateway-fmt",
    "sampler-drain",
)


def roleof(case):
    return case.split("-")[0]


@contextmanager
def pc(role, image):
    with sp.Popen(
        ["node", "platforms/ia32/bridge.mjs", role, "0", image], stdout=sp.PIPE
    ) as proc:
        try:
            with socket.create_connection(
                ("127.0.0.1", int(proc.stdout.readline())), timeout=20
            ) as sock:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                yield sock
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def stack(image, arch):
    if arch == "arm":
        return BASE + layout(image)[3][0][0]
    with image.open("rb") as f:
        (addr,) = [
            s["st_value"]
            for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
            if "6STACKS" in s.name
        ]
        return addr


def exercise_role(sock, case, header):
    role = roleof(case)
    log = []

    def expect(rx, tx=b""):
        if tx:
            sock.sendall(tx)
        log.append([tx.hex(), receive(sock, rx).hex()])

    if role == "pipeline":
        if header is not None:
            expect(message(0, header))
        expect(bytes([42]))
    elif role == "gateway":
        for i in [0, 1, 0xFF0080FF]:
            expect(response(i), request(i))
    else:
        expect(message(int(role == "actuator"), header))
        if role == "monitor":
            expect(message(5))
            expect(message(6), message(3, 51))
            expect(message(5), message(3, 29))
        elif role == "actuator":
            expect(message(7), message(4, 1) + message(5) + message(6))
            expect(message(8), message(4) + message(5))
        else:
            log.extend(
                exercise(sock, "Draining", False, 1)
                if case == "sampler-drain"
                else exercise(sock, "Tagged", True, 2)
            )
    return log


def configure(tmp, case):
    role = roleof(case)
    if case == role:
        return Path("apps") / role
    dest = tmp / case
    sp.run([sys.executable, "sdk/compose.py", "new", role, dest], check=True)
    cfg = dest / "system.toml"
    if role == "pipeline":
        cfg.write_text(
            'role = "pipeline"\n'
            + "".join(f'{k} = "{v[0]}"\n' for k, v in SCHEMA[role].items())
        )
    elif role == "sampler":
        cfg.write_text(
            cfg.read_text()
            .replace("true", "false")
            .replace("Tagged", "Draining")
            .replace("buffers = 2", "buffers = 1")
        )
    else:
        cfg.write_text(
            cfg.read_text()
            .replace("compact", "fmt")
            .replace("full", case.split("-")[1])
        )
    return dest


def capture(arch, case, src):
    role = roleof(case)
    folder = OUT / arch / case
    folder.mkdir(exist_ok=True, parents=True)
    work = Path("target/sdk20-custom" if case == "pipeline-custom" else "target/sdk20")
    work.mkdir(exist_ok=True)
    image = work / "monitor.elf"
    sp.run(
        [
            sys.executable,
            "sdk/compose.py",
            "build",
            src,
            "--platform",
            arch,
            "-o",
            image,
        ],
        check=True,
    )
    cfg = plan(src, arch)
    assert cfg["role"] == role
    header = (
        stack(image, arch)
        if role != "gateway" and (role != "pipeline" or arch == "arm")
        else None
    )
    with pc(role, image) if arch == "ia32" else device(work.name, "monitor") as sock:
        log = exercise_role(sock, case, header)
    shutil.copyfile(image, folder / image.name)
    if arch == "arm":
        shutil.copyfile(image.with_suffix(".ram"), folder / "monitor.ram")
    shutil.copyfile(src / "system.toml", folder / "system.toml")
    (folder / "frames.json").write_text(json.dumps(log) + "\n")
    print("PASS", arch, case, len(log), flush=True)


def verify():
    records = []
    for case in CASES:
        streams = []
        for arch in ["ia32", "arm"]:
            folder = OUT / arch / case
            image = folder / "monitor.elf"
            log = json.loads((folder / "frames.json").read_bytes())
            role = roleof(case)
            header = (
                stack(image, arch)
                if role != "gateway" and (role != "pipeline" or arch == "arm")
                else None
            )

            class Peer(Replay):
                def recv(self, n):
                    tx, rx = self.items.pop()
                    assert self.pending == bytes.fromhex(tx) and n == len(
                        bytes.fromhex(rx)
                    )
                    self.pending = b""
                    return bytes.fromhex(rx)

            peer = Peer(log)
            assert exercise_role(peer, case, header) == log and not peer.items
            streams.append(log if header is None else log[1:])
            if arch == "arm":
                s = report(image)
                sizes = [s["flash"], s["static_ram"], s["kernel"], max(s["users"])]
                assert sizes[2] < 2048 and sizes[3] < 1024
            else:
                with image.open("rb") as f:
                    loads = [
                        s
                        for s in ELFFile(f).iter_segments()
                        if s["p_type"] == "PT_LOAD"
                    ]
                    sizes = [
                        sum(s[k] for s in loads) for k in ("p_filesz", "p_memsz")
                    ] + ["", ""]
            records.append(
                [
                    case,
                    arch,
                    len(log),
                    *sizes,
                    hashlib.sha256(image.read_bytes()).hexdigest(),
                ]
            )
        assert streams[0] == streams[1], case
    return records


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if "--check" not in sys.argv:
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            for case in sys.argv[1:] or CASES:
                src = configure(Path(tmp).resolve(), case)
                for arch in ["ia32", "arm"]:
                    capture(arch, case, src)
    if len(sys.argv) == 1 or "--check" in sys.argv:
        data = [
            [
                "case",
                "arch",
                "frames",
                "file_B",
                "static_or_loaded_B",
                "msp",
                "task_max",
                "sha256",
            ],
            *verify(),
        ]
        matrix = OUT / "matrix.csv"
        if "--check" in sys.argv:
            assert list(csv.reader(matrix.read_text().splitlines())) == [
                list(map(str, r)) for r in data
            ]
        else:
            with matrix.open("w", newline="") as f:
                csv.writer(f, lineterminator="\n").writerows(data)
        print("SDK cross-platform PASS", len(data) - 1)
