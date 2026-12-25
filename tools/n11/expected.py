def trace(v):
    if "pipeline" in v:
        return bytes([0, 1, 0, 1, 42, 126])
    first, other = (1, 0) if "priority" in v else (0, 1)
    return bytes(
        [255, 0, first, other, 255, 0, first, other, first, 255]
        + ([] if v == "compact" else [0, 0, 1, 0, 255])
        + [126]
    )
