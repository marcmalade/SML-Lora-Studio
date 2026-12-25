"""Bound animated inputs before handing them to the browser or a supported decoder."""


def gif_frames(data, *, poster=False):
    pos = 13 + (3 << (1 + (data[10] & 7)) if data[10] & 128 else 0)
    frames = duration = delay = 0
    canvas_width = int.from_bytes(data[6:8], "little")
    canvas_height = int.from_bytes(data[8:10], "little")
    while pos < len(data):
        tag = data[pos]
        pos += 1
        if tag == 59 and frames and pos == len(data):
            return frames, duration
        if tag == 44 and pos + 9 < len(data):
            width = int.from_bytes(data[pos + 4:pos + 6], "little")
            height = int.from_bytes(data[pos + 6:pos + 8], "little")
            if not (0 < width <= canvas_width and 0 < height <= canvas_height):
                raise ValueError("Invalid GIF frame dimensions.")
            flags = data[pos + 8]
            pos += 9 + (3 << (1 + (flags & 7)) if flags & 128 else 0)
            if pos >= len(data) or not 2 <= data[pos] <= 8:
                break
            pos += 1
            frames += 1
            duration += max(20, delay)
            delay = 0
        elif tag == 33 and pos < len(data):
            if data[pos] == 249:
                delay = int.from_bytes(data[pos + 3:pos + 5], "little") * 10
            pos += 1
        else:
            break
        while pos < len(data):
            size = data[pos]
            pos += 1 + size
            if not size:
                if poster and frames:
                    return data[:pos] + b";"
                break
    raise ValueError("Invalid or truncated GIF.")


def animated(data, dimensions):
    if data.startswith((b"GIF87a", b"GIF89a")):
        frames, duration = gif_frames(data)
    elif data[8:16] == b"WEBPVP8X" and data[20] & 2:
        pos = 12
        frames = duration = 0
        while pos + 8 <= len(data):
            size = int.from_bytes(data[pos + 4:pos + 8], "little")
            if data[pos:pos + 4] == b"ANMF":
                if size < 24:
                    raise ValueError("Invalid WebP animation frame.")
                if pos + size + 8 > len(data):
                    raise ValueError("Truncated animation frame.")
                width = int.from_bytes(data[pos + 14:pos + 17], "little") + 1
                height = int.from_bytes(data[pos + 17:pos + 20], "little") + 1
                if width > dimensions[0] or height > dimensions[1]:
                    raise ValueError("Invalid WebP animation dimensions.")
                frames += 1
                duration += int.from_bytes(data[pos + 20:pos + 23], "little")
            pos += 8 + size + size % 2
        if not frames or pos != len(data):
            raise ValueError("Invalid WebP animation.")
    else:
        return False
    if frames > 500 or duration > 120000 or frames * dimensions[0] * dimensions[1] > 256_000_000:
        raise ValueError("Animation exceeds 500 frames, two minutes or 256 million frame pixels.")
    return frames > 1

def first_frame(data):
    """Rewrap the first compressed frame without invoking an optional pixel decoder."""
    if data.startswith((b"GIF87a", b"GIF89a")):
        return gif_frames(data, poster=True), "gif"
    pos = 12
    while pos + 8 <= len(data):
        size = int.from_bytes(data[pos + 4:pos + 8], "little")
        if data[pos:pos + 4] == b"ANMF":
            frame = data[pos + 24:pos + 8 + size]
            if frame[:4] == b"ALPH":
                frame = b"VP8X" + (10).to_bytes(4, "little") + bytes((16, 0, 0, 0)) + data[pos + 14:pos + 20] + frame
            if frame[:4] not in (b"VP8X", b"VP8 ", b"VP8L"):
                break
            return b"RIFF" + (4 + len(frame)).to_bytes(4, "little") + b"WEBP" + frame, "webp"
        pos += 8 + size + size % 2
    raise ValueError("No still preview could be extracted.")
