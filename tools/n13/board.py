"""Independent downstream build and machine checks. Python is only the test driver."""

from pathlib import Path as P
import os, sys, json, tempfile, shutil

sys.path.insert(0, "tools/n12")
import observe as obs
import external as ext

assert __debug__
a = sys.argv[1]
target = obs.targets[a]
out = obs.out = P(os.getenv("TT_PROTECTION_OUT", "results/open-assembly/n13"))
out.mkdir(exist_ok=True, parents=True)


def save(key, x):
    (out / f"{a}-{key}.json").write_text(json.dumps(x, indent=2) + "\n", newline="\n")


def suite(d):
    ext.install(d)
    for comp in ["dispatch", "protection", "control", "resource-guards"]:
        base = P("components") / comp
        for p in [base / "Cargo.toml", *(base / "src").glob("*.rs")] + (
            [base / "entry.rs"] if comp == "dispatch" else []
        ):
            (d / p).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, d / p)
    business = P("examples/n12/level/application/src/level.rs")
    (d / business).parent.mkdir(parents=True)
    shutil.copyfile(business, d / business)
    project = P("examples/n13/level")
    shutil.copytree(
        project, d / project, ignore=shutil.ignore_patterns("target", "cargo-home")
    )
    p = d / project
    code = ext.inventory(d)
    save("inputs", code)
    images = {}
    opts = ["build", "--release", "--frozen", "--target", target]
    for mode in sys.argv[2:] or [
        "direct",
        "held",
        "managed",
        "held,managed",
        "shift",
        "held,shift",
        "held,managed,shift",
        "probe",
        "probe,shift",
        "held,stats",
    ]:
        flags = [] if mode == "direct" else ["--features", mode]
        ext.cargo(p, *opts, *flags)
        f = p / "target" / target / "release/level"
        key = "n13-" + mode.replace(",", "-")
        print(key, flush=True)
        v = obs.run(a, key, f, "stats" in mode, True)
        images[mode] = v
        save("images", images)
        print(v["sizes"], v.get("active", {}).get("joint"), flush=True)
        if mode in ("held", "probe"):
            save(mode + "-wrap", obs.run(a, key + "-wrap", f, False, True, 43, False))
    lib = p / "application/src/lib.rs"
    original = lib.read_bytes()
    rejects = {}
    for name, err, body in [
        ("opaque", "E0616", "fn bad(t:tt_protection::Task){let _=t.0;}"),
        ("issuer", "E0603", "fn bad(t:Ticket){let _=tt_protection::Request(t,1);}"),
        (
            "no_ack",
            "E0599",
            "fn bad(f:&mut Delivery<'_,false>,v:tt_protection::ResultRecord){f.ack(v);}",
        ),
        ("foreign_fifo", "E0277", "fn bad(_:Delivery<'_,true,()> ){}"),
        (
            "last_access",
            "E0502",
            "fn bad(d:&mut tt_protection::Domain<tt_protection::FreeList<2>>,t:tt_protection::Task){let s=d.saved(t).unwrap(); d.discard(t); core::hint::black_box(s);}",
        ),
        (
            "aliased",
            "E0499",
            "fn bad(b:&mut [[u8;1];2]){let a=Flow::new(b);let x=Flow::new(b);core::hint::black_box((a,x));}",
        ),
    ]:
        lib.write_bytes(original + b"\n" + body.encode())
        rejects[name] = ext.cargo(p, *opts, reason=err)
    lib.write_bytes(original)
    save("rejects", rejects)
    for name, h in code.items():
        assert ext.sha(d / name) == h


with tempfile.TemporaryDirectory(dir=P("target").resolve()) as tmp:
    suite(P(tmp))
