"""Fetch the fixed third-party trees into the ignored build directory."""

import hashlib
import sys
import tarfile
import urllib.request
from pathlib import Path

root = Path("target/rtos")
root.mkdir(parents=True, exist_ok=True)


def fetch(repo, rev, name):
    dest = root / (name if name == "freertos" else name + "-" + rev)
    if (dest / ".revision").exists():
        assert (dest / ".revision").read_text() == rev
        return
    archive = root / (name + ".tgz")
    if not archive.exists():
        tmp = archive.with_suffix(".part")
        urllib.request.urlretrieve(
            f"https://codeload.github.com/{repo}/tar.gz/{rev}", tmp
        )
        tmp.replace(archive)
    expected = {
        "cmsis": "fd95acec1d8c1b88618814315bd34785eefdbf4c8df4bd4c39748685ef59ad0d",
        "freertos": "ca416d4da65a616c3a221b353ccf6dbff835cb671a8918b0fa3cfd453223cea0",
        "zephyr": "90cfcc135619e3cf06d92b35b94495b9acf6767c82fa37962b8bc22708f88609",
    }
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected[name]:
            raise ValueError("source archive checksum: " + name)
    with tarfile.open(archive) as tar:
        prefix = tar.next().name.split("/")[0]
        assert prefix.endswith(rev)
        tar.extractall(root, filter="data")
    if dest != root / prefix:
        (root / prefix).rename(dest)
    (dest / ".revision").write_text(rev)
    print(name, rev, flush=True)


fetch(
    "FreeRTOS/FreeRTOS-Kernel", "9c048e0c71ee43630394981a86f5265bc57131e4", "freertos"
)
if "--free" not in sys.argv:
    fetch(
        "zephyrproject-rtos/zephyr",
        "6ed0a3557f9bc6fc20c9381394579c4390a8c3bf",
        "zephyr",
    )
    fetch(
        "zephyrproject-rtos/cmsis", "b0612c97c1401feeb4160add6462c3627fe90fc7", "cmsis"
    )
