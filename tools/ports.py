"""Check the three new application ports. Never overwrite the published runs."""

import hashlib, json, sys, subprocess as sp, statistics, csv
from pathlib import Path
from board import device, request, response, message, receive, gateway
from measure import ELFFile

systems = ["ia32", "freertos", "zephyr"]
roles = ["monitor", "actuator", "gateway"]
out = Path("target/ports")
out.mkdir(exist_ok=True)


def quiet(sock, timeout):
    sock.settimeout(timeout)
    try:
        data = sock.recv(1)
    except TimeoutError:
        return
    finally:
        sock.settimeout(14)
    raise ValueError(("unexpected response or EOF", data))


def check(system):
    with device(system, "monitor") as s:
        receive(s, message(0)[:4])
        base = s.makefile("rb", buffering=0)
        with base:
            addr = bytearray()
            while len(addr) < 4:
                part = base.read(4 - len(addr))
                if not part:
                    raise EOFError()
                addr.extend(part)
        assert int.from_bytes(addr, "little") % 4 == 0
        receive(s, message(5))
        for value, kind in [(50, None), (51, 6), (30, None), (29, 5)]:
            s.sendall(message(3, value))
            if kind:
                receive(s, message(kind))
            else:
                quiet(s, 0.5)
    print(system, "50/51/30/29 PASS", flush=True)
    with device(system, "gateway") as s:
        s.sendall(bytes(32))
        quiet(s, 0.15)
        for i in (0, 1, 0xFF0080FF):
            frame = request(i)
            for n in (0, 8, 16):
                s.sendall(frame[n : n + 8])
                quiet(s, 0.03)
            s.sendall(frame[24:])
            receive(s, response(i))
        s.sendall(b"".join(request(i) for i in range(3, 6)))
        receive(s, b"".join(response(i) for i in range(3, 6)))
        quiet(s, 0.05)
    print(system, "malformed, fragmented, binary and burst PASS", flush=True)
    sp.run(
        [sys.executable, "tools/console.py", "--" + system, "--test"],
        check=True,
        timeout=100,
    )
    gateway(system, 1000)


def layout(image, system):
    result = {"sha256": hashlib.sha256(image.read_bytes()).hexdigest()}
    with image.open("rb") as f:
        elf = ELFFile(f)
        seg = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        result["file_bytes"] = sum(s["p_filesz"] for s in seg)
        result["loaded_bytes"] = sum(s["p_memsz"] for s in seg)
        if system != "ia32":
            base = 0x20000000
            extent = (
                max(s["p_vaddr"] + s["p_memsz"] for s in seg if s["p_vaddr"] >= base)
                - base
            )
            table = elf.get_section_by_name(".symtab")
            names = (
                ["stacks", "idle"]
                if system == "freertos"
                else ["stacks", "z_idle_stacks", "z_interrupt_stacks", "z_main_stack"]
            )
            stacks = {
                name: table.get_symbol_by_name(name)[0]["st_size"] for name in names
            }
            result.update(
                ram_span=extent,
                stack_symbols=stacks,
                ram_excluding_stacks=extent - sum(stacks.values()),
            )
    return result


def summarize():
    summary = {}
    rows = []
    for system in systems:
        path = Path("target", system)
        group = {name: layout(path / (name + ".elf"), system) for name in roles}
        samples = json.loads((path / "times.json").read_text())
        assert len(samples) == 1000 and min(samples) > 0
        rows.append(samples)
        group["median_ms"] = statistics.median(samples)
        summary[system] = group
    with (out / "rtt.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sample", *systems])
        for i, row in enumerate(zip(*rows, strict=True), 1):
            w.writerow([i, *row])
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    for system in systems:
        if len(sys.argv) == 1 or system in sys.argv[1:]:
            check(system)
    if len(sys.argv) == 1 or "--summary" in sys.argv:
        summarize()
