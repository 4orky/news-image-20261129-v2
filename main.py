#!/usr/bin/env python3
"""Copy the finished front page to the grader's output location.

The picture itself was produced at build time and lives in this
repository as entry.png: a single-page newspaper front page that sums
up Sunday 29 November 2026 — two elections, two conflicts, a school
blast and a clinic attack, with a ticker of three more stories along
the foot.

This script draws nothing and talks to no network. It reads the PNG
that ships with the repo, makes sure it is a real PNG of the size the
bounty allows, drops an exact copy at /output/entry.png (or wherever
MAKEFUN_OUTPUT_DIR points), and then reads the copy back to prove the
bytes are unchanged. Because the source file never changes, the two
runs the grader performs always agree byte for byte.

Python 3.13, standard library only.
"""

import hashlib
import os
import struct
import sys

SOURCE_NAME = "entry.png"
OUTPUT_NAME = "entry.png"

# The bounty gate: at most 1 MiB, at most 1024 by 1024 pixels.
BYTE_LIMIT = 1_048_576
WANTED_WIDTH = 1024
WANTED_HEIGHT = 1024

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def fail(reason):
    print("error: " + reason, file=sys.stderr)
    sys.exit(1)


def png_dimensions(data):
    """Pull (width, height) out of the IHDR chunk of a PNG byte string.

    Returns None when the bytes are not a PNG at all. A PNG starts with
    its 8-byte magic, then a 4-byte length, the letters "IHDR", and the
    width and height as two big-endian 32-bit integers.
    """
    if data[:8] != PNG_MAGIC:
        return None
    if len(data) < 24 or data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source_path = os.path.join(here, SOURCE_NAME)

    try:
        with open(source_path, "rb") as handle:
            picture = handle.read()
    except OSError as exc:
        fail("cannot read %s: %s" % (source_path, exc))

    if len(picture) > BYTE_LIMIT:
        fail("%s is %d bytes, over the 1 MiB limit"
             % (SOURCE_NAME, len(picture)))

    dimensions = png_dimensions(picture)
    if dimensions is None:
        fail("%s is not a PNG file" % SOURCE_NAME)
    if dimensions != (WANTED_WIDTH, WANTED_HEIGHT):
        fail("%s is %dx%d, expected 1024x1024"
             % (SOURCE_NAME, dimensions[0], dimensions[1]))

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as exc:
        fail("cannot create %s: %s" % (out_dir, exc))

    target_path = os.path.join(out_dir, OUTPUT_NAME)
    try:
        with open(target_path, "wb") as handle:
            handle.write(picture)
        with open(target_path, "rb") as handle:
            written = handle.read()
    except OSError as exc:
        fail("cannot write %s: %s" % (target_path, exc))

    if written != picture:
        fail("bytes at %s do not match %s" % (target_path, SOURCE_NAME))

    digest = hashlib.sha256(picture).hexdigest()
    print("wrote %s: %d bytes, 1024x1024 PNG, sha256 %s"
          % (target_path, len(picture), digest))


if __name__ == "__main__":
    main()
