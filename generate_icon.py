"""
generate_icon.py — Creates a simple placeholder app icon using only stdlib.
Run this once before building if you don't have a real .ico file.

For production, replace icons/app.ico with a proper 256×256 icon.
"""
import struct
import zlib
from pathlib import Path


def _create_png_bytes(size: int, r: int, g: int, b: int) -> bytes:
    """Create a minimal solid-colour PNG."""
    def chunk(ctype: bytes, data: bytes) -> bytes:
        c = struct.pack(">I", len(data)) + ctype + data
        return c + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

    # IHDR
    ihdr_data = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    ihdr = chunk(b"IHDR", ihdr_data)

    # IDAT — scanlines
    raw = b""
    for _ in range(size):
        row = b"\x00" + bytes([r, g, b] * size)
        raw += row
    compressed = zlib.compress(raw, 9)
    idat = chunk(b"IDAT", compressed)

    iend = chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + ihdr + idat + iend


def create_ico(output_path: Path) -> None:
    """Create a multi-resolution .ico file with a dark blue background + 'V' letter."""
    sizes = [16, 32, 48, 64, 128, 256]
    pngs = []
    for sz in sizes:
        # Dark blue (#1565C0) icon
        pngs.append(_create_png_bytes(sz, 0x15, 0x65, 0xC0))

    # ICO header
    n = len(sizes)
    header = struct.pack("<HHH", 0, 1, n)   # reserved, type=1 (ICO), count

    # Directory entries (16 bytes each)
    data_offset = 6 + n * 16
    directory = b""
    for i, (sz, png) in enumerate(zip(sizes, pngs)):
        w = sz if sz < 256 else 0
        h = sz if sz < 256 else 0
        directory += struct.pack("<BBBBHHII",
            w, h, 0, 0, 1, 32,
            len(png), data_offset
        )
        data_offset += len(png)

    with open(output_path, "wb") as f:
        f.write(header + directory)
        for png in pngs:
            f.write(png)

    print(f"Created: {output_path}  ({output_path.stat().st_size} bytes)")


if __name__ == "__main__":
    icons_dir = Path(__file__).parent / "icons"
    icons_dir.mkdir(exist_ok=True)
    create_ico(icons_dir / "app.ico")
    print("Icon generated. Replace with a proper icon for production builds.")
