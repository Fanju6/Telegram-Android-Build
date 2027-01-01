#!/usr/bin/env python3
"""Verify the single-ABI APK and confirm key upstream DEX class names survive."""
import re
import shutil
import struct
import sys
from pathlib import Path
from zipfile import ZipFile

ABIS = {"arm64-v8a"}
REQUIRED_CLASSES = {
    b"Lorg/telegram/messenger/MessagesController;",
    b"Lorg/telegram/messenger/AndroidUtilities;",
    b"Lorg/telegram/ui/LaunchActivity;",
}


def class_names(data):
    """Read class definitions, not merely strings that might reference a class."""
    if not data.startswith(b"dex\n"):
        raise ValueError("Unexpected DEX format")
    u32 = lambda i: struct.unpack_from("<I", data, i)[0]
    string_count, strings, type_count, types = struct.unpack_from("<IIII", data, 56)
    class_count, classes = struct.unpack_from("<II", data, 96)
    for i in range(class_count):
        class_idx = u32(classes + i * 32)
        if class_idx >= type_count:
            raise ValueError("Invalid DEX type index")
        string_idx = u32(types + class_idx * 4)
        if string_idx >= string_count:
            raise ValueError("Invalid DEX string index")
        offset = u32(strings + string_idx * 4)
        # Skip unsigned LEB128 UTF-16 string length.
        while data[offset] & 0x80:
            offset += 1
        offset += 1
        end = data.index(b"\x00", offset)
        yield data[offset:end]


def package(apk, out):
    with ZipFile(apk) as original:
        found = {
            i.filename.split("/")[1] for i in original.infolist()
            if i.filename.startswith("lib/") and i.filename.endswith(".so")
            and len(i.filename.split("/")) >= 3
        }
        if found != ABIS:
            raise ValueError(f"Unexpected APK ABI inventory: {sorted(found)}")
        missing = REQUIRED_CLASSES.copy()
        for name in original.namelist():
            if re.fullmatch(r"classes(?:\d+)?\.dex", name):
                missing.difference_update(class_names(original.read(name)))
        if missing:
            raise ValueError(f"Missing original Telegram DEX class definitions: {sorted(missing)}")
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(apk, out / "arm64.apk")
    print("Verified ARM64-only native libraries and original Telegram DEX class names.")


if __name__ == "__main__":
    package(Path(sys.argv[1]), Path(sys.argv[2]))
