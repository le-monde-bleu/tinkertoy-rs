"""R34 bounded contracts. Evidence is owned by the SDK, never by an application."""

import json, tomllib
import hashlib
from pathlib import Path
import component_model as model

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path(__file__).with_name("contract_evidence.json")
MODES = {"full", "auto", "manual"}
GUARDS = {"ready", "book"}


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def resolve(rules, facts):
    """Positive, acyclic provenance. No assumptions by mutual assertion."""
    known = dict(facts)
    active = set()

    def visit(key):
        if key in active:
            raise ValueError(f"contract cycle at {key}")
        if key in known:
            return known[key]
        if key not in rules:
            raise ValueError(f"unknown evidence source: {key}")
        active.add(key)
        parents = rules[key]
        if not parents:
            raise ValueError(f"no evidence: {key}")
        result = all([visit(parent) for parent in parents])
        active.remove(key)
        known[key] = result
        return result

    for key in rules:
        if key in facts:
            raise ValueError(f"conflicting evidence: {key}")
        visit(key)
    return known


def package_binding(path, kind):
    manifest = tomllib.loads((path / "Cargo.toml").read_text(encoding="utf8"))
    dep = "tinkertoy-rs" if kind == "lifecycle" else "tt-interfaces"
    expected = ROOT if kind == "lifecycle" else ROOT / "src/interfaces"
    deps = manifest.get("dependencies", {})
    if (
        set(manifest) != {"package", "dependencies"}
        or set(manifest["package"]) - {"name", "version", "edition", "publish"}
        or (path / "build.rs").exists()
        or set(deps) != {dep}
        or not isinstance(deps[dep], dict)
        or set(deps[dep]) != {"path"}
        or not isinstance(deps[dep]["path"], str)
        or (path / deps[dep]["path"]).resolve() != expected.resolve()
    ):
        raise ValueError("unverified package binding: " + kind)


def check(spec, path, mode, peer=None, manual=None, withdraw=()):
    if mode not in MODES:
        raise ValueError("unknown contract mode")
    if (mode == "manual") != (manual is not None):
        raise ValueError(
            "manual mode requires an explicit guard set; other modes forbid one"
        )
    if manual not in (None, "both", "ready", "book", "none"):
        raise ValueError("unknown manual guard")
    withheld = set(withdraw)
    if not withheld <= GUARDS:
        raise ValueError("unknown evidence withdrawal")
    nodes = spec["components"]
    model.verify(nodes)
    cfg = spec["config"]
    platform = spec["platform"]
    if nodes != model.components(cfg, platform):
        raise ValueError("provider graph conflicts with configuration")
    g = {n["provides"]: n for n in nodes}
    impl = {k: n["implementation"] for k, n in g.items()}
    role = impl["application"]
    if role not in ("sampler", "edge", "lifecycle"):
        raise ValueError("no R34 profile for " + role)
    lock = json.loads(LOCK.read_bytes())
    if lock["version"] != 1:
        raise ValueError("unknown evidence schema")
    provenance = {}

    def pin(group, location=None):
        entries = lock["groups"].get(group)
        if not entries:
            raise ValueError("missing SDK evidence: " + group)
        for rel, expected in entries.items():
            actual = location if location is not None else ROOT / rel
            if not actual.is_file() or digest(actual) != expected:
                raise ValueError(f"stale evidence {group}: {rel}")
        provenance[group] = entries

    package_binding(path, role)
    pin("core")
    pin(platform)
    pin(role)
    pin(role + "_app", path / "src/lib.rs")
    choices = []

    def decision(key, owner, location, action, reason, sources):
        choices.append(
            dict(
                obligation=key,
                owner=owner,
                location=location,
                action=action,
                reason=reason,
                evidence=sources,
            )
        )

    facts = {}
    rules = {}
    selected = set()
    if role == "lifecycle":
        if peer is not None:
            raise ValueError("peer conflicts with lifecycle")
        s, m, t = cfg["scheduler"], cfg["memory"], cfg["lifecycle"]
        if impl["queue"] not in ("linked", "lazy") or impl["allocator"] not in (
            "free_list",
            "buddy",
        ):
            raise ValueError("unverified Ready or Book provider")
        if s != dict(
            levels=4,
            queue=impl["queue"],
            retention="drop",
            policy="round_robin",
            preempt=True,
            create="higher",
            wake="balance",
            priority="keep",
            self_priority="balance",
            tick="countdown",
            quantum=2,
        ):
            raise ValueError("unverified ready order or activation policy")
        if (
            m
            != dict(
                heap="none",
                allocator=impl["allocator"],
                alignment="constant",
                align_bytes=8,
            )
            or t["properties"] != "packed"
            or t["initializer"] != "checked"
            or t["finalizer"] != "count"
        ):
            raise ValueError(
                "stack publication needs checked initializer, packed properties, alignment and counted retirement"
            )
        pair = [impl["queue"], impl["allocator"], impl["controller"]]
        facts = {
            "observed_pair": pair in lock["pairs"],
            "fifo_peers": s["policy"] == "round_robin",
            "fixed_slots": g["allocator"]["resources"]
            == dict(slots=4, slot_bytes=1024 if platform == "arm" else 4096),
            "ready_history": "ready" not in withheld,
            "book_history": "book" not in withheld,
        }
        rules = {
            "ordered": ["observed_pair", "fifo_peers", "ready_history"],
            "disjoint": ["observed_pair", "fixed_slots", "book_history"],
        }
        proofs = resolve(rules, facts)
        required = {
            guard
            for guard, key in [("ready", "ordered"), ("book", "disjoint")]
            if not proofs[key]
        }
        selected = (
            GUARDS.copy()
            if mode == "full" or manual == "both"
            else required if mode == "auto" else set() if manual == "none" else {manual}
        )
        if required - selected:
            raise ValueError(
                "manual omission lacks proof: " + ",".join(sorted(required - selected))
            )
        if selected:
            pin("guards")
        for guard, owner, key in [
            ("ready", "Multi", "ordered"),
            ("book", "Controller", "disjoint"),
        ]:
            retain = guard in selected
            reason = (
                "missing paired evidence"
                if guard in required
                else (
                    "explicit guard"
                    if retain
                    else "pinned built-in under matched R33 history"
                )
            )
            decision(
                guard,
                owner,
                "runtime" if retain else "assembly",
                "keep" if retain else "omit",
                reason,
                rules[key],
            )
        decision(
            "frame",
            "port",
            "runtime",
            "keep",
            "check slot and saved SP before publication",
            ["fixed_slots", "lifecycle"],
        )
        decision(
            "retire",
            "port",
            "trusted",
            "keep",
            "kernel stack and no restore after exit",
            ["lifecycle", platform],
        )
        spec["assembly"] = model.generate(nodes, selected)
    else:
        if withheld or manual not in (None, "none"):
            raise ValueError("ready/book guards do not apply to this graph")
        if impl["pool"] == "external":
            package_binding(Path(spec["dependencies"]["backend"]), "pool")
            pin("bitmap", Path(spec["dependencies"]["backend"]) / "src/lib.rs")
        r = g["protocol"]["resources"]
        protocol = impl["protocol"]
        expected = {"Tagged": "tagged", "OneShot": "single", "Draining": "drain"}[
            protocol
        ]
        if peer is None and protocol != "Tagged":
            raise ValueError("peer assumption required: " + expected)
        if peer is not None and peer != expected:
            raise ValueError("peer conflicts with wire protocol")
        facts = {
            "tagged": protocol == "Tagged",
            "overlap": r["shared"] and r["buffers"] > 1,
            "serialized": True,
        }
        decision(
            "wire",
            "Endpoint" if role == "sampler" else "Lane",
            "runtime",
            "keep",
            (
                "match the current request"
                if protocol == "Tagged"
                else "quarantine until terminal or barrier"
            ),
            [protocol, impl["queue"]],
        )
        decision(
            "producer",
            "peer",
            "trusted",
            "keep",
            {
                "tagged": "one clean session per boot",
                "single": "one terminal response per issue",
                "drain": "ordered barrier after producer stops",
            }[expected],
            [expected],
        )
        decision(
            "commit",
            "consumer",
            "runtime",
            "keep",
            "retain on refusal; compare original byte",
            ["bitmap" if impl["pool"] == "external" else "core", role + "_app"],
        )
        if role == "edge":
            decision(
                "loan",
                "Channel",
                "type+runtime",
                "keep",
                "stop before return; match domain independently of notice",
                ["edge", "core"],
            )
            decision(
                "alarm",
                "Edge",
                "runtime",
                "keep",
                "confirm after restoration and goal match",
                [platform, "edge"],
            )
    spec["contracts"] = dict(
        version=1,
        mode=mode,
        guards=sorted(selected),
        facts=facts,
        rules=rules,
        withdrawn=sorted(withheld),
        decisions=choices,
        sources=provenance,
        baseline=lock["baseline"],
    )
    return spec
