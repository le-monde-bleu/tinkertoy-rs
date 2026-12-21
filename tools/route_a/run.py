"""Run from repository root with Python 3.10+ and installed thumbv7m-none-eabi."""
import csv
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import product

OUT = Path(os.environ.get("ROUTE_RESULTS", "results/2026-12-21-route-a"))
TOOLS = Path("tools/route_a")
RULES = dict(slot="Slot", task="Generation", local="Local", request="Tagged", drain="Drain")
TARGET = "thumbv7m-none-eabi"
FLAGS = ["rustc", "--edition=2021", "--target", TARGET, "-Copt-level=s",
         "-Cpanic=abort", "-Ccodegen-units=1"]


def sections(path):
    data = path.read_bytes()
    assert data[:6] == b"\x7fELF\x01\x01"
    offset = struct.unpack_from("<I", data, 32)[0]
    stride, count, strings = struct.unpack_from("<HHH", data, 46)
    headers = [struct.unpack_from("<10I", data, offset+i*stride) for i in range(count)]
    names = data[headers[strings][4]:]
    flash = ram = 0
    obj = None
    for name, kind, flags, addr, off, size, link, _, _, _ in headers:
        if flags & 2:
            flash += size if kind != 8 else 0
            ram += size if flags & 1 else 0
        if kind == 2:
            symbols = data[headers[link][4]:]
            for pos in range(off, off+size, 16):
                n, ptr = struct.unpack_from("<II", data, pos)
                if symbols[n:n+13] == b"OBJECT_BYTES\0":
                    h = headers[struct.unpack_from("<H", data, pos+14)[0]]
                    obj = struct.unpack_from("<I", data, h[4]+ptr-h[3])[0]
    assert obj and flash
    return flash, ram, obj


def measure(tmp, config):
    name, queue, source = config
    rule = RULES[name]
    stem = tmp / "_".join(config)
    types = stem.with_suffix(".rs")
    types.write_text(f"type P=Packet<<{rule} as Rule>::Key>;\n"
                     f"type App=Sampler<{rule},{queue}<P>,{source}<P>>;", encoding="utf8")
    elf = stem.with_suffix(".elf")
    subprocess.run(FLAGS+[TOOLS/"footprint.rs", "-Clto", "-Clink-arg=--entry=probe",
                   "--extern", f"tinkertoy_rs={tmp/'libtinkertoy_rs.rlib'}", "-o", elf],
                   env=dict(os.environ, ROUTE_TYPES=str(types.resolve())), check=True)
    return (*map(str.lower, config), *sections(elf))


def save(name, header, rows):
    with (OUT/name).open("w", encoding="utf8", newline="") as fp:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(header.split(","))
        writer.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["rustc", "-Vv"], check=True)
    result = subprocess.check_output(["cargo", "test", "--offline", "--release",
              "--test", "identity", "--test", "route_a", "--", "--nocapture",
              "--test-threads=1"], text=True)
    print(result)
    pairs = [s.split(",") for s in re.findall(r"PAIR,([^\r\n]+)", result)]
    assert len(pairs) == 2
    save("shared.csv", "rule,words,divergent_words,shortest", pairs)
    rows = [s.split(",") for s in re.findall(r"ROW,([^\r\n]+)", result)]
    configs = list(product(RULES, ["Shift","Ring"], ["Timer","Device"]))
    assert len(rows) == len(configs) and {tuple(r[:3]) for r in rows} == {
        tuple(map(str.lower,c)) for c in configs}
    save("matrix.csv", "rule,queue,source,words,oracle_states,divergent_words,shortest", rows)
    with tempfile.TemporaryDirectory() as d, ThreadPoolExecutor(3) as pool:
        tmp = Path(d)
        subprocess.run(FLAGS+["--crate-name=tinkertoy_rs","--crate-type=rlib",
                       "src/lib.rs","--out-dir",tmp],check=True)
        sizes = list(pool.map(lambda c: measure(tmp,c), configs))
    save("arm.csv","rule,queue,source,flash_sections_B,static_ram_B,object_B",sizes)


if __name__ == "__main__":
    main()
