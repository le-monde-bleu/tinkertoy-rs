"""Workspace-specific crate closure and linked Rust source-line audit. Run at repo root."""

import collections, hashlib, json, os, posixpath, re, shutil, subprocess as sp, sys, tempfile
from pathlib import Path as P

sys.path.insert(0, "../tinkertoy-rs-open/.emu")
from elftools.elf.elffile import ELFFile

here = P("experiments/p1011")
targets = ("thumbv7m-none-eabi", "i686-unknown-linux-gnu")
env = dict(os.environ, CARGO_INCREMENTAL="0", CARGO_PROFILE_RELEASE_DEBUG="2")
for k in (
    "RUSTC_BOOTSTRAP",
    "CARGO_TARGET_DIR",
    "RUSTFLAGS",
    "CARGO_ENCODED_RUSTFLAGS",
):
    env.pop(k, None)


def locations(text):
    md = dict(re.findall(r"^!(\d+) = (.+)$", text, re.M))
    files = {
        k: posixpath.normpath(m[1].replace("\\\\", "/"))
        for k, v in md.items()
        if (m := re.search(r'!DIFile\(filename: "(.*?)"', v))
    }
    lines = collections.defaultdict(set)
    for l in text.splitlines():
        if (
            not l.startswith(" ")
            or "!dbg !" not in l
            or "llvm.dbg." in l
            or "#dbg_" in l
        ):
            continue
        loc = md[re.search(r"!dbg !(\d+)", l)[1]]
        m = re.search(r"line: (\d+),.*scope: !(\d+)", loc)
        if not m or m[1] == "0":
            continue
        s = md[m[2]]
        while not (a := re.search(r"file: !(\d+)", s)):
            s = md[re.search(r"scope: !(\d+)", s)[1]]
        file = files[a[1]]
        if not file.startswith(("core/", "/rustc/", "library/")):
            lines[file].add(int(m[1]))
    return {p: len(v) for p, v in sorted(lines.items())}


def audit(w, t, old):
    def cargo(*args, expand=False):
        e = dict(env, RUSTC_BOOTSTRAP="1") if expand else env
        return sp.check_output(["cargo", *args], cwd=w, env=e).decode()

    meta = json.loads(
        cargo(
            "metadata",
            "--format-version=1",
            "--frozen",
            "--filter-platform",
            t,
            "--features",
            "tt-irrigation/boot,tt-smoke/boot",
        )
    )
    packages = {p["id"]: p for p in meta["packages"]}
    assert all(p["source"] is None for p in packages.values())
    deps = {
        packages[n["id"]]["name"]: {
            packages[d["pkg"]]["name"]
            for d in n["deps"]
            if any(k["kind"] is None for k in d["dep_kinds"])
        }
        for n in meta["resolve"]["nodes"]
    }
    assert not deps["tt-startup"]
    expanded = {}
    owners = {}
    bins = {}
    for p in packages.values():
        name = p["name"]
        base = P(p["manifest_path"]).parent.relative_to(w).as_posix()
        owners[base] = name
        for target in p["targets"]:
            if target["kind"] == ["custom-build"]:
                continue
            isbin = target["kind"] == ["bin"]
            key = "bin:" + target["name"] if isbin else name
            args = ["rustc", "-q", "--release", "--frozen", "-p", name, "--target", t]
            if "boot" in p["features"]:
                args += ["--features", "boot"]
            if isbin:
                args += ["--bin", target["name"]]
                deps[key] = deps[name] | {name}
                if name == "tt-irrigation":
                    bins[target["name"]] = args
            else:
                args += ["--lib"]
            # Inspection only. No bootstrap flags on measured IR or firmware.
            body = cargo(*args, "--", "-Zunpretty=expanded", expand=True)
            assert len(body) > 100
            hits = re.findall(
                r"\bunsafe\b|\b(?:global_asm|asm)!|#\s*\[\s*(?:link_section|export_name|no_mangle)\b",
                body,
            )
            expanded[key] = len(hits)
            assert bool(hits) == (key == "tt-startup" or old and isbin), (key, hits[:8])
            if isbin and not old:
                assert "static INSTALL" in body and "bind::<" in body

    def closure(roots):
        seen = set()
        todo = list(roots)
        while todo:
            k = todo.pop()
            if k not in seen:
                seen.add(k)
                todo.extend(deps[k])
        return seen

    out = {}
    for role, args in bins.items():
        cargo(*args, "--", "--emit=llvm-ir,link")
        release = w / "target" / t / "release"
        (ir,) = list((release / "deps").glob(role + "-*.ll"))
        text = ir.read_text(encoding="utf8")
        assert "tt_startup" in text and "demo_" + role in text
        files = locations(text)
        root = "bin:" + role
        trusted = closure(k for k in closure([root]) if expanded[k])
        bycrate = collections.Counter()
        for path, n in files.items():
            (owner,) = [v for k, v in owners.items() if path.startswith(k + "/")]
            if owner == "tt-irrigation" and P(path).name in (
                role + ".rs",
                "event_port.rs",
            ):
                owner = root
            bycrate[owner] += n
        assert bycrate["tt-startup"] and bycrate[root] and bycrate["demo-" + role]
        total = sum(bycrate.values())
        tcb = sum(bycrate[c] for c in trusted)
        image = release / role
        with image.open("rb") as f:
            elf = ELFFile(f)
            symbols = {
                s.name: s for s in elf.get_section_by_name(".symtab").iter_symbols()
            }

            def slot(new, legacy):
                (s,) = [
                    v for k, v in symbols.items() if (legacy in k if old else k == new)
                ]
                assert s["st_size"] > 0 and s["st_value"] % 4 == 0
                return s["st_value"], s["st_size"]

            a, b = slot("tt_state", "machine5STATE")
            c, d = slot("tt_stacks", "machine6STACKS")
            assert a + b <= c or c + d <= a
            assert c % (8 if t.startswith("thumb") else 16) == 0
            if not old:
                assert {"tt_boot", "tt_trap"} <= symbols.keys()
                assert not any("7INSTALL" in k or "4bind17h" in k for k in symbols)
            size = (
                sum(
                    s["sh_size"]
                    for s in elf.iter_sections()
                    if s["sh_flags"] & 2 and s["sh_type"] != "SHT_NOBITS"
                )
                if t.startswith("thumb")
                else sum(
                    s["p_filesz"]
                    for s in elf.iter_segments()
                    if s["p_type"] == "PT_LOAD"
                )
            )
            bss = elf.get_section_by_name(".bss")["sh_size"]
        out[role] = dict(
            trusted=sorted(trusted),
            files=files,
            bycrate=bycrate,
            total=total,
            tcb=tcb,
            percent=round(100 * tcb / total, 1),
            code=size,
            bss=bss,
            state=b,
            stacks=d,
            sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        )
        print(t, role, tcb, total, size, flush=True)
    assert len(out) == 3
    return dict(
        edges={k: sorted(v) for k, v in deps.items()},
        expanded_hits=expanded,
        images=out,
    )


if not __debug__:
    raise RuntimeError("enable Python assertions")
for stage in sys.argv[1:] or ["before", "after"]:
    assert stage in ("before", "after")
    with tempfile.TemporaryDirectory(prefix="tt-lcs-", dir=P.home()) as tmp:
        w = P(tmp)
        for folder in (
            ".cargo",
            "foundation",
            "composition",
            "modules",
            "systems/smoke",
            "systems/irrigation",
            "apps/actuator",
            "apps/monitor",
            "apps/gateway",
        ):
            shutil.copytree(folder, w / folder, ignore=shutil.ignore_patterns("target"))
        for name in ("Cargo.lock", "Cargo.toml"):
            shutil.copy(name, w)
        if stage == "before":
            sp.run(
                ["git", "apply", "--no-index", "--unidiff-zero", "-"],
                input=(here / "before.patch").read_bytes().replace(b"\r\n", b"\n"),
                cwd=w,
                check=True,
            )
        data = {"rustc": sp.check_output(["rustc", "-Vv"]).decode()}
        for t in targets:
            data[t] = audit(w, t, stage == "before")
        (here / ("lcs-" + stage + ".json")).write_text(
            json.dumps(data, indent=2, sort_keys=True) + "\n", newline="\n"
        )
