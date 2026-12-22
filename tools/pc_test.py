"""Use the Cortex-M test oracle unchanged for the PC serial protocol."""

import json
import subprocess as sp
from board import message, request, response

vectors = {
    "headers": [message(i)[:4].hex() for i in range(2)],
    "levels": [message(3, v).hex() for v in [50, 51, 30, 29, 65]],
    "water": [message(4, v).hex() for v in [0, 1]],
    "alerts": [message(i).hex() for i in range(5, 9)],
    "requests": [request(i).hex() for i in [0, 1, 2, 3, 4, 5, 0xFF0080FF]],
    "replies": [response(i).hex() for i in [0, 1, 2, 3, 4, 5, 0xFF0080FF]],
}
sp.run(
    ["node", "platforms/ia32/network.mjs"],
    input=json.dumps(vectors),
    text=True,
    check=True,
    timeout=90,
)
