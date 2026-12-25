"""Experiment only. Consume sealed Cargo outputs; never build or choose a component."""

from pathlib import Path
import csv, hashlib, json, shutil, struct, sys

sys.path[:0] = ["tools", "tools/route_a", "tools/paper", "sdk"]
import platform20 as board
from compare23 import measure

work = Path("target/n2")
out = Path("results/native/n2")
targets = {"arm": "thumbv7m-none-eabi", "ia32": "i686-unknown-linux-gnu"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(path, arch):
    with path.open("rb") as stream:
        elf = board.ELFFile(stream)
        entry = elf.header.e_entry
        assert elf.elfclass == 32 and elf.little_endian
        sym = elf.get_section_by_name(".symtab")
        sections = {
            s.name: s.data_size for s in elf.iter_sections() if s["sh_flags"] & 2
        }
        funcs = sum(
            s["st_size"] for s in sym.iter_symbols() if s["st_info"].type == "STT_FUNC"
        )
        segments = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        loads = [
            [
                s["p_vaddr"],
                s["p_filesz"],
                s["p_memsz"],
                s["p_flags"],
                hashlib.sha256(s.data()).hexdigest(),
            ]
            for s in segments
        ]
        assert any(
            addr <= (entry & ~1) < addr + size and flags & 1
            for addr, size, _, flags, _ in loads
        )
        if arch == "arm":
            assert elf.header.e_machine == "EM_ARM"
            vectors = elf.get_section_by_name(".vectors")
            assert vectors["sh_addr"] == 0
            v = struct.unpack("<23I", vectors.data())
            assert (
                v[0] == 0x20002000
                and v[1] == entry == sym.get_symbol_by_name("reset")[0]["st_value"]
            )
            assert (
                v[11]
                == v[15]
                == v[22]
                == sym.get_symbol_by_name("switch")[0]["st_value"]
            )
            assert v[1] & 1 and v[11] & 1 and sections[".stacks"] == 1040
            boot = dict(msp=v[0], reset=v[1], switch=v[11])
        else:
            assert elf.header.e_machine == "EM_386"
            raw = path.read_bytes()[:8192]
            offset = raw.index(struct.pack("<I", 0x1BADB002))
            h = struct.unpack_from("<III", raw, offset)
            assert offset % 4 == 0 and h[1] == 0 and sum(h) % 2**32 == 0
            assert entry == sym.get_symbol_by_name("_start")[0]["st_value"] == 0x10000C
            boot = dict(multiboot_offset=offset, start=entry)
        return dict(
            sha256=digest(path),
            entry=entry,
            boot=boot,
            loads=loads,
            sections=sections,
            function_symbol_bytes=funcs,
        )


def main():
    out.mkdir(parents=True, exist_ok=True)
    iso = json.loads((work / "isolation.json").read_bytes())
    assert iso["missing_flags"] == "rejected"
    assert not any(
        s.startswith("sdk/") or s.endswith((".py", "system.toml", "generated.rs"))
        for s in iso["sources"]
    )
    hashes = {(x["variant"], x["target"]): x["sha256"] for x in iso["images"]}
    expected = json.loads(Path("results/native/n1/traces.json").read_bytes())
    data = {}
    rows = []
    for arch, target in targets.items():
        for mode in ["sdk", "native", "isolated"] + (
            ["mapped"] if arch == "ia32" else []
        ):
            label = f"{mode}-{arch}"
            path = work / (
                f"{mode}-{target}.elf"
                if mode in ("native", "isolated")
                else label + ".elf"
            )
            evidence = inspect(path, arch)
            if mode in ("native", "isolated"):
                assert hashes[mode, target] == evidence["sha256"]
            folder = Path("target", "n2-" + label)
            folder.mkdir(exist_ok=True)
            image = folder / "monitor.elf"
            shutil.copyfile(path, image)
            trials = []
            for _ in range(10 if arch == "arm" else 3):
                assert digest(image) == evidence["sha256"]
                header = board.stack(image, arch) if arch == "arm" else None
                with (
                    board.device(folder.name, "monitor")
                    if arch == "arm"
                    else board.pc("pipeline", image)
                ) as sock:
                    sock.settimeout(15)
                    frames = board.exercise_role(sock, "pipeline", header)
                assert (
                    frames == expected[f"pipeline/{arch}/default"]
                    and frames[-1][1] == "2a"
                )
                trials.append(dict(frames=frames, sizes=measure(image, arch)))
            assert len({tuple(t["sizes"][:2]) for t in trials}) == 1
            maxima = [max(col) for col in zip(*(t["sizes"] for t in trials))]
            print(label, [t["sizes"][2:] for t in trials], flush=True)
            evidence["boots"] = trials
            data[label] = evidence
            rows.append(
                [
                    mode,
                    arch,
                    *maxima,
                    evidence["function_symbol_bytes"],
                    len(trials),
                    evidence["sha256"],
                ]
            )
            print(rows[-1][:-1], flush=True)
    for arch in targets:
        assert data["sdk-" + arch]["boot"] == data["native-" + arch]["boot"]
    for name, doc in (("images", data), ("isolation", iso)):
        (out / (name + ".json")).write_text(
            json.dumps(doc, indent=2) + "\n", newline="\n"
        )
    with (out / "sizes.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            "mode arch flash_or_filesz static_or_memsz msp_watermark task_watermark function_symbol_bytes boots sha256".split()
        )
        writer.writerows(rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
