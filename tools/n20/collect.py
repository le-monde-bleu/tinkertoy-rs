"""Import the same named observations as N19. Reject stale receipts, mixed inputs and binaries."""

from pathlib import Path as P
import sys, json, zipfile, hashlib, subprocess as sp

assert __debug__
base = "8facad23ac28fa5ece2712a185f614edd054432f"
r = P("results/open-assembly")
source = P(sys.argv[1]).resolve()
final = P(sys.argv[2]).resolve()
lab = P(sys.argv[3])
pin = source.parent / "tinkertoy-rs-20test/target/pins36.json"
assert (
    source != P.cwd()
    and sp.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    == base
)
before, out = r / "n19", r / "n20"
scratch = final / r / "n18"


# The clones contain historical result files written *after* pins36.
# A detached checkout writes its HEAD log after populating the checkout.
starts = {d: (d / ".git/logs/HEAD").stat().st_mtime for d in (source, final)}


def fresh(f):
    minimum = max(
        [pin.stat().st_mtime] + [t for d, t in starts.items() if d in f.parents]
    )
    assert f.stat().st_mtime >= minimum, f
    return f.read_bytes()


def save(name, data):
    (out / name).write_text(
        json.dumps(data, sort_keys=True, indent=2) + "\n", newline="\n"
    )


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lines(f):
    return fresh(f).decode(errors="replace").splitlines()


def passed(f):
    return [
        x.split()[1]
        for x in lines(f)
        if x.startswith("test ") and x.endswith(" ... ok")
    ]


for p in [
    *json.loads((before / "scope.json").read_bytes())["inputs"],
    "assembly/arm.rs",
    "assembly/ia32.rs",
    "host/contract-check/open.tsv",
    "host/contract-check/evidence.tsv",
]:

    def normalize(f):
        return f.read_bytes().replace(b"\r\n", b"\n")

    assert normalize(final / p) == normalize(P(p)), p
    if not p.startswith(
        (
            "assembly/",
            "components/dispatch/",
            "host/contract-check/open.tsv",
            "host/contract-check/review/",
        )
    ):
        assert normalize(source / p) == normalize(P(p)), p
for f in P("host/contract-check/review").glob("*.txt"):
    assert (final / f).read_text() == f.read_text()
for f in before.iterdir():
    if f.name.startswith(("arm-", "ia32-")) or f.name in ("kit.json", "limits.json"):
        (out / f.name).write_bytes(fresh(scratch / f.name))
(out / "review/sections.json").write_bytes(
    fresh(source / r / "n18" / "review/sections.json")
)
candidate = fresh(source / "target/n6/candidate.tsv")
(out / "review/candidate.tsv").write_bytes(candidate)
for line in candidate.decode().splitlines()[1:]:
    t, k, digest, receipt = line.split()
    a = "arm" if t.startswith("thumb") else "ia32"
    mode = {
        "lazy-free_list": "default",
        "linked-free_list": "linked",
        "lazy-buddy": "buddy",
        "lazy-free_list-kill": "kill",
    }[k]
    assert sha(fresh(source / "target/n6" / a / f"observe-{mode}-full.elf")) == digest
    assert sha(fresh(source / r / "n14/legacy" / f"{a}-{k}.json")) == receipt

# Re-read each station ELF before discarding build artifacts.
sys.path.insert(0, ".emu")
from elftools.elf.elffile import ELFFile
import io

symbols = {}
for key in json.loads((before / "station-sizes.json").read_bytes()):
    data = fresh(final / "target" / ("n18-" + key) / "monitor.elf")
    assert sha(data) == json.loads((out / (key + ".json")).read_bytes())["sha"]
    table = ELFFile(io.BytesIO(data)).get_section_by_name(".symtab")
    names = sorted(s.name for s in table.iter_symbols() if s.name)
    symbols[key] = {"sha": sha(data), "names": names}
save("symbols.json", symbols)

target = final / "target"
assert (
    sp.check_output(["git", "rev-parse", "HEAD"], cwd=final, text=True).strip() == base
)
# The first scratch copy ran independent legacy suites and the frozen controls.
# Only the final checkout supplies measurements for consumers of tt-dispatch.
independent = set(
    "collect paths relay checker pin recheck same ready matrixarm matrixia32 sections20 cases18arm cases18ia32 activity18 repeat19".split()
)
jobs = {}
for name in [
    *json.loads((before / "jobs.json").read_bytes()),
    "isolate20",
    "recheck20",
    "controlarm",
    "controlia32",
    "bind20arm",
    "bind20ia32",
]:
    if name in ("ablate19", "layout19"):
        continue
    key = name.replace("19", "20") if name != "repeat19" else name
    parent = source / "target" if key in independent else target
    if key in ["routes20", "isolate20", "recheck20"]:
        parent = P("target")
    receipt = key
    if key in ("controlarm", "controlia32"):
        parent = source / "target"
        receipt = key.replace("control", "level")
    if not (parent / (receipt + ".exit")).is_file():
        parent = parent / "n14"
    assert int(fresh(parent / (receipt + ".exit"))) == 0, key
    log = lines(parent / (receipt + ".log"))
    jobs[key] = dict(
        exit=0,
        lines=len(log),
        passed=[
            s
            for s in log
            if s.startswith(("PASS ", "test ", "clean ", "added ", "changed "))
        ],
    )
for a in ["arm", "ia32"]:
    name = "bind20" + a + ".json"
    (out / name).write_bytes(fresh(target / name))
save("jobs.json", jobs)
for f in (before / "review").glob("*.json"):
    if not f.name.endswith("-review.json") and f.name != "sections.json":
        (out / "review" / f.name).write_bytes(f.read_bytes())
for name in ("control-thermal", "thermal-0"):
    for ext in (".json", ".gz"):
        file = name + ext
        (out / ("first-" + file)).write_bytes(
            fresh(source / "target/activity18-traces" / file)
        )
        assert fresh(source / "target/repeat19-traces" / file) == fresh(
            source / r / "n15/activity" / file
        )
tests = {}
for key in json.loads((before / "tests.json").read_bytes()):
    group, case = key.split("/")
    if group == "legacy":
        tests[key] = passed(lab / ("miri-" + case + ".log"))
    elif case not in ("capacity", "routes"):
        tests[key] = passed(target / f"n17-{group}-{case}.log")
for name, file in [
    ("capacity", target / "capacity18.log"),
    ("routes", P("target/routes20.log")),
]:
    both = passed(file)
    assert len(both) == 8 and sorted(both[:4]) == sorted(both[4:]), name
    tests["host/" + name], tests["miri/" + name] = both[:4], both[4:]
save("tests.json", tests)
with zipfile.ZipFile(before / "regression.zip") as previous, zipfile.ZipFile(
    out / "regression.zip", "w", zipfile.ZIP_DEFLATED
) as z:
    for key in previous.namelist():
        group, name = key.split("/", 1)
        rerun = (
            group == "n14-full"
            or (
                group == "n14"
                and not name.startswith("legacy/")
                and name != "same-path.json"
            )
            or (
                group == "n14-replay"
                and (
                    "-fixed-" in name
                    or name.startswith(
                        (
                            "level-tests",
                            "geometry-",
                            "n10/",
                            "n11-arm-open-",
                            "arm-open.",
                            "ia32-open.",
                            "arm-open-kit",
                            "ia32-open-kit",
                        )
                    )
                    or name.endswith("-rejects.json")
                    and "/" not in name
                    or name.endswith(("-denied.json", "-wrap.json"))
                    and "/" not in name
                )
            )
            or (group == "n15" and name.startswith(("external-", "renamed-")))
        )
        if key == "n14/legacy/observed.tsv":
            # Bind to the eight actual B observations, independently of C's re-link.
            z.writestr(key, candidate)
            continue
        f = (final if rerun else source) / r / key
        if group == "n14" and "-review" in name:
            f = (
                final
                / "target/n14"
                / ("kit-ia32" if name.startswith("ia32") else "kit-arm")
                / "target/candidate"
                / name
            )
        if f.name.endswith("-review.json"):
            assert f.read_bytes() == (out / "review" / f.name).read_bytes()
        assert f.suffix in (".json", ".gz", ".csv", ".tsv", ".txt")
        z.writestr(key, fresh(f))
print("PASS", len(jobs), "groups and", len(tests), "test lists")
