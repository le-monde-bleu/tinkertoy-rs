"""Launch three LM3S811 boards and the Rust controller. --test drives the CLI."""

import os, contextlib, socket, subprocess as sp, sys, time, queue, threading
from pathlib import Path


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def check(proc):
    lines = queue.Queue()

    def read():
        for line in proc.stdout:
            lines.put(line.strip())
        lines.put(None)

    threading.Thread(target=read, daemon=True).start()

    def expect(prefix):
        line = lines.get(timeout=20)
        print(line, flush=True)
        if not line or not line.startswith(prefix):
            raise ValueError((line, prefix))

    def send(command):
        proc.stdin.write(command + "\n")
        proc.stdin.flush()

    expect("ready")
    expect("forward dry")
    time.sleep(0.2)
    send("soil 65")
    expect("forward wet")
    expect("forward ack")
    send("water 0")
    time.sleep(0.1)
    send("dry")
    expect("empty")
    send("water 1")
    send("dry")
    time.sleep(0.1)
    send("wet")
    expect("forward ack")
    send("coap")
    expect("gateway 1 PASS")
    send("gateway 10 1")
    expect("gateway 10 PASS")
    send("exit")
    if proc.wait(timeout=4) != 0:
        raise RuntimeError("controller")
    print("three-board controller PASS")


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
    proc.wait(timeout=5)


if __name__ == "__main__":
    sp.run(["cargo", "build", "--example", "controller"], check=True)
    test = "--test" in sys.argv
    version = next(
        (v for v in ("ia32", "freertos", "zephyr") if "--" + v in sys.argv), "rust"
    )
    env = dict(os.environ, TINKERTOY_BOARD=version)
    args = dict(creationflags=getattr(sp, "CREATE_NO_WINDOW", 0))
    qemu = next(
        Path("target").glob("xpack-qemu-*/bin/qemu-system-arm.exe"), "qemu-system-arm"
    )
    with contextlib.ExitStack() as stack:
        ports = []
        for role in ("monitor", "actuator", "gateway"):
            p = port()
            while p in ports:
                p = port()
            ports.append(p)
            image = Path("target") / version / (role + ".elf")
            cmd = [
                qemu,
                "-accel",
                "tcg,tb-size=32",
                "-M",
                "lm3s6965evb" if version == "zephyr" else "lm3s811evb",
                "-display",
                "none",
                "-monitor",
                "none",
                "-serial",
                "null",
                "-serial",
                f"tcp:127.0.0.1:{p},server=on,wait=on",
                "-kernel",
                image,
            ]
            if test and (role == "monitor" or (role == "actuator" and version == "rust")):
                cmd += ["-icount", "shift=3,sleep=off"]
            if version == "ia32":
                cmd = ["node", "ia32/bridge.mjs", role, str(p)]
            proc = sp.Popen(cmd, **args)
            stack.callback(stop, proc)
        time.sleep(1)
        cmd = ["target/debug/examples/controller", *map(str, ports)]
        if test:
            proc = sp.Popen(cmd, stdin=sp.PIPE, stdout=sp.PIPE, text=True, env=env)
            stack.callback(stop, proc)
            check(proc)
        else:
            sp.run(cmd, check=True, env=env)
