from pathlib import Path as P
import hashlib,subprocess

def reference(out,f):
    if out.name=="n14-replay" and f.startswith("host/contract-check/"):
        return subprocess.check_output(["git","show","76f1dc6:"+f])
    return P(f).read_bytes()


def verify(out, prior, read, rows, load, digest):
    paths = load("paths.json")
    assert set(paths) >= {
        a + "/" + k for a in ["arm", "ia32"] for k in ["buddy_heap", "retain"]
    }
    for k, v in paths.items():
        if k.split("/")[-1] not in ("buddy_heap", "retain"):
            assert v["random_path"]["sizes"] != v["baseline"]["sizes"]
        assert (
            v["same_sources"]
            and v["controlled"]
            == v["baseline"]
            == read(prior / "n4.json")["native/" + k]
        )
        assert v["random_path"]["trace"] == v["controlled"]["trace"]
        assert v["fixed_sha"] == v["controlled"]["sha256"]
    r = out / "regression"
    assert len(load("regression/exits.json")) == 38 and not any(
        load("regression/exits.json").values()
    )
    for f, h in load("regression/compatibility.json").items():
        if digest(P(f)) != h:
            assert hashlib.sha256(reference(out,f).replace(b"\r\n",b"\n")).hexdigest() == h, f
    for group in ["n6", "n7"]:
        for f, h in read(r / group / "sha256.json").items():
            assert digest(r / group / f) == h
    for name in [
        "n6/sizes.csv",
        "n6/units.csv",
        "n6/regression.csv",
        "n7/sizes.csv",
        "n7/coverage.csv",
    ]:

        def stable(p):
            return [
                {k: v for k, v in row.items() if k not in ["sha256", "digest"]}
                for row in rows(p)
            ]

        assert stable(prior / name) == stable(r / name), name

    def miri(d):
        result = []
        for f in ["n6/host.json", "n6/checks.json", "n7/checks.json"]:
            for suite, lines in read(d / f).items():
                if suite == "n5host.log" or (
                    f != "n6/host.json" and "miri" not in suite
                ):
                    continue
                result.extend(
                    (suite, l[5:].split(" ...")[0])
                    for l in lines
                    if l.startswith("test ")
                    and (l.endswith(" ... ok") or " ... depth=" in l)
                )
        return sorted(result)

    assert len(miri(r)) == 68 and miri(prior) == miri(r)
    assert (r / "n6/observed.tsv").read_text() == reference(out,"host/contract-check/evidence.tsv").decode().replace("\r\n","\n")
    assert (
        len(read(r / "n6/prior.json")) == 188
        and len(read(r / "n6/previous5.json")) == 112
    )
    assert len(read(r / "n7/images.json")) == 26
    for k, v in read(r / "n7/images.json").items():
        assert v["sizes"] == read(prior / "n7/images.json")[k]["sizes"]
    assert [(v["case"], v["exit"]) for v in read(r / "n9-cases.json")] == [
        (v["case"], v["exit"]) for v in read(prior / "n9-cases.json")
    ]
    assert len(read(r / "n9-boots.json")) == 4
