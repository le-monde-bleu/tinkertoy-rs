"""Boot the cleanly built SDK ELFs and the matching R16 binaries with the same inputs."""

import json, sys, shutil, struct, time, zipfile
from pathlib import Path
from develop17 import BUILD, OUT, ROLES, table
from interaction16 import exercise
from board import device, receive, message, request, response
from measure import layout, BASE, report


def run(label, root):
    trace = []

    def send(sock, frame):
        sock.sendall(frame)
        trace.append(["tx", frame.hex()])

    def expect(sock, frame):
        trace.append(["rx", receive(sock, frame).hex()])

    role = "monitor" if label in ("peak", "peak-slots", "sampler") else label
    path = root / (role + ".elf")
    with device(root.name, role) as sock:
        sock.settimeout(30)
        if role != "gateway":
            expect(sock, message(int(role == "actuator"), BASE + layout(path)[3][0][0]))
        if label == "monitor":
            expect(sock, message(5))
            for level, code in [(50, None), (51, 6), (30, None), (29, 5)]:
                send(sock, message(3, level))
                if code:
                    expect(sock, message(code))
                else:
                    sock.settimeout(0.35)
                    try:
                        raise AssertionError(sock.recv(8))
                    except TimeoutError:
                        trace.append(["quiet", level])
                    sock.settimeout(30)
        elif label == "actuator":
            for code, v in [(4, 1), (5, 0), (6, 0)]:
                send(sock, message(code, v))
            expect(sock, message(7))
            for code in [6, 4, 5]:
                send(sock, message(code))
            expect(sock, message(8))
        elif label == "gateway":
            send(sock, bytes(32))
            for i in range(3):
                for j in range(0, 32, 8):
                    send(sock, request(i)[j : j + 8])
                    time.sleep(0.02)
                expect(sock, response(i))
            send(sock, b"".join(request(i) for i in range(3, 6)))
            expect(sock, b"".join(response(i) for i in range(3, 6)))
        elif label == "sampler":
            trace.extend(exercise(sock, "Tagged", True, 2))
        else:

            def frame(op, c, n, v):
                send(
                    sock,
                    struct.pack(
                        "<BBBHBBB",
                        165,
                        op,
                        c,
                        n,
                        v,
                        op ^ c ^ (n & 255) ^ (n >> 8) ^ v,
                        90,
                    ),
                )

            for i, (owner, value, peak) in enumerate(
                [
                    (0, 42, 42),
                    (1, 7, 7),
                    (0, 9, 42),
                    (1, 19, 19),
                    (0, 97, 97),
                    (1, 18, 19),
                ],
                1,
            ):
                frame(1, owner, 65535, 0)
                expect(sock, struct.pack("<BHB", 1, i, 0))
                frame(2, 0, i, value)
                expect(sock, bytes([5, 0, 0, 0]))
                frame(5, 0, 0, 0)
                expect(sock, struct.pack("<BHB", 16 + owner, i, peak))
    r = report(path)
    assert 0 < r["kernel"] < 2048 and 0 < max(r["users"]) < 1024
    dest = OUT / root.name
    dest.mkdir(exist_ok=True)
    for ext in [".elf", ".ram"]:
        shutil.copyfile(path.with_suffix(ext), dest / (label + ext))
    (dest / (label + ".json")).write_text(json.dumps(trace, indent=2) + "\n")
    print(root.name, label, r, flush=True)
    return [
        root.name,
        label,
        r["flash"],
        r["static_ram"],
        r["kernel"],
        " ".join(map(str, r["users"])),
        r["sha256"],
    ]


def main():
    rows = []
    for version in ["baseline", "package", "variant", "custom"]:
        root = Path("target") / ("sdk-" + version)
        root.mkdir(exist_ok=True)
        for label in ["peak-slots", "peak"] if version == "custom" else ROLES:
            if version == "variant" and label == "sampler":
                continue
            role = label if label in ROLES[:3] else "monitor"
            image = root / (role + ".elf")
            if version == "baseline":
                if label == "sampler":
                    shutil.copyfile(
                        OUT.parents[1]
                        / (
                            "2026-12-22-developer"
                            if OUT.parent.name.endswith("-attribution")
                            else "2026-12-22-interaction"
                        )
                        / "uart/Ring-Tagged-1-2/monitor.elf",
                        image,
                    )
                else:
                    with zipfile.ZipFile(OUT.parent / "before.zip") as z:
                        image.write_bytes(z.read(image.name))
            else:
                shutil.copyfile(
                    BUILD / (label + ("-alt" if version == "variant" else "") + ".elf"),
                    image,
                )
            rows.append(run(label, root))
    table("images.csv", "build,task,flash,static_ram,msp,users,sha256", rows)


if __name__ == "__main__":
    main()
