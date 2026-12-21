"""Closed, typed wiring language. The compiler only lowers these concrete paths."""

from dataclasses import dataclass

# Source facts are trusted contracts, not inferred from arbitrary driver code.
# Fields: echoes submission cookie, synchronously quiesces, Rust source.
SOURCES = {
    "timer": (True, True, "Timer"),
    "adc": (True, True, "Device"),
    "raw": (False, True, "Device"),
    "stream": (False, False, None),
}
# Operations reachable from each event client, including callback-initiated SVCs.
CALLS = {
    "actuator": {"post"},
    "monitor": {"post", "register"},
    "editor": {"register"},
    "admin": {"register", "unregister"},
}
QUEUES = {"ring": "Ring", "shift": "Shift"}


@dataclass(frozen=True)
class Route:
    source: str
    via: str
    ends: tuple[str, ...]

    @classmethod
    def parse(cls, wire):
        src, via, outputs = wire.split(">")
        ends = tuple(outputs.split("+"))
        if src in SOURCES and via in QUEUES and ends in (("a",), ("a", "b")):
            return cls(src, via, ends)
        if (
            src in ("actuator", "monitor")
            and via == "svc"
            and ends in (("app",), ("app", "editor"), ("app", "admin"))
        ):
            return cls(src, via, ends)
        raise ValueError(wire)


def infer(route):
    if route.via == "svc":
        # Union the operations of every client connected to the service.
        effects = set().union(
            *(CALLS[route.source if c == "app" else c] for c in route.ends)
        )
        if not effects <= {"register", "unregister", "post"}:
            raise ValueError("unrecognized event effect")
        if "unregister" in effects:
            return "full"
        return "replace" if "register" in effects else "fixed"

    cookie, barrier, _ = SOURCES[route.source]
    # A completion may survive cancellation in either FIFO. Both queues preserve
    # packet contents. A fan-out can deliver a valid sequence to the wrong owner.
    if cookie:
        return "local" if len(route.ends) == 1 else "request"
    if barrier and len(route.ends) == 1:
        return "drain"
    raise ValueError("no usable completion identity or private barrier")


def handwritten(route):
    # Strong baseline: a reusable lookup table. It need not repeat a rule for
    # every queue or application. Authored separately from the effect solver.
    if route.via == "svc":
        return {
            "admin": "full",
            "editor": "replace",
            "app": {"actuator": "fixed", "monitor": "replace"}[route.source],
        }[route.ends[-1]]
    if route.source in ("adc", "timer"):
        return "request" if "b" in route.ends else "local"
    if route.source == "raw" and route.ends == ("a",):
        return "drain"
    raise ValueError("unsupported route")


def config(route, policy):
    if route.via == "svc":
        return {
            "fixed": ["--cfg", "route_fixed"],
            "replace": ["--cfg", "route_replace"],
            "full": [],
        }[policy]
    rule = {"request": "Tagged", "local": "Local", "drain": "Drain"}[policy]
    src = SOURCES[route.source][2]
    if (
        src is None
        or (route.source == "raw" and rule != "Drain")
        or (rule == "Drain" and len(route.ends) != 1)
    ):
        raise ValueError("cannot invent a completion cookie")
    return (
        f"type P=Packet<<{rule} as Rule>::Key>;\n"
        f"type Endpoint=Sampler<{rule},{QUEUES[route.via]}<P>,{src}<P>>;\n"
        f"type App=[Endpoint;{len(route.ends)}];\n"
        f"const STEPS:usize={1 if src == 'Timer' else 3};\n"
    )


def resolve(wire):
    """No manual policy or reference manifest is required by this entry point."""
    route = Route.parse(wire)
    return config(route, infer(route))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Emit board rustc flags or sampler Rust aliases"
    )
    parser.add_argument("wire")
    try:
        value = resolve(parser.parse_args().wire)
    except ValueError as exc:
        parser.error(str(exc))
    print(" ".join(value) if isinstance(value, list) else value)
