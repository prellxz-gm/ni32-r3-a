#!/usr/bin/env python3
"""Entrypoint for the ni32-r3-a make.fun entry.

Copies the pre-rendered front page (entry.png, 1024x1024, made by
build_entry.py) into the grader's output directory. Stdlib only: no
image libraries, no network, no subprocesses. The output directory is
created with mkdir only — never removed or emptied, because the grader
may mount it (rmdir of a mount point fails).
"""
import hashlib
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ENTRY = os.path.join(HERE, "entry.png")


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, "entry.png")
    with open(ENTRY, "rb") as fh:
        magic = fh.read(8)
    if magic != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("entry.png is not a PNG file")
    if os.path.getsize(ENTRY) > 1048576:
        raise SystemExit("entry.png exceeds the 1 MiB limit")
    shutil.copyfile(ENTRY, dest)
    # Verify the copy byte-for-byte: a truncated copy must fail loudly
    # instead of shipping a corrupt entry to the grader.
    with open(ENTRY, "rb") as fh:
        src_hash = hashlib.sha256(fh.read()).hexdigest()
    with open(dest, "rb") as fh:
        dst_hash = hashlib.sha256(fh.read()).hexdigest()
    if src_hash != dst_hash:
        raise SystemExit("copy verification failed: %s != %s" % (dst_hash, src_hash))
    print("wrote %s (%d bytes, sha256 %s)" % (dest, os.path.getsize(dest), dst_hash[:12]))


if __name__ == "__main__":
    main()
