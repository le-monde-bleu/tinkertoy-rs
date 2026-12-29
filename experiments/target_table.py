"""Read a rustc #[used] data section without running or linking a target."""
import struct


def table_bytes(obj, symbol):
    data = obj.read_bytes()
    if data[:6] != b"\x7fELF\x01\x01":
        raise ValueError("expected little-endian ELF32")
    off, = struct.unpack_from("<I", data, 32)
    stride, count, names = struct.unpack_from("<HHH", data, 46)
    headers = [struct.unpack_from("<10I", data, off + i * stride) for i in range(count)]

    def section(h):
        return data[h[4]:h[4] + h[5]]

    strings = section(headers[names])
    table, = [section(h) for h in headers if h[1] == 1 and
              symbol in strings[h[0]:].split(b"\0", 1)[0]]
    return table
