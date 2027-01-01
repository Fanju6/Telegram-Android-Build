#!/usr/bin/env python3
"""Verify the universal APK's ABI inventory and derive an ARM64-only APK."""
import shutil
import sys
from pathlib import Path
from zipfile import ZipFile

ABIS = {"armeabi-v7a", "arm64-v8a", "x86", "x86_64"}


def abi_of(name):
    parts = name.split("/")
    return parts[1] if len(parts) > 2 and parts[0] == "lib" and parts[-1].endswith(".so") else None


def signature_entry(name):
    upper = name.upper()
    return upper.startswith("META-INF/") and (upper.endswith((".SF", ".RSA", ".DSA", ".EC")) or upper == "META-INF/MANIFEST.MF")


def package(apk, out):
    out.mkdir(parents=True, exist_ok=True)
    with ZipFile(apk) as original:
        found = {abi_of(i.filename) for i in original.infolist()} - {None}
        if found != ABIS:
            raise ValueError(f"Unexpected universal APK ABI inventory: {sorted(found)}")
        shutil.copyfile(apk, out / "universal.apk")
        with ZipFile(out / "arm64.apk", "w", allowZip64=True) as slim:
            for entry in original.infolist():
                parts = entry.filename.split("/")
                abi = parts[1] if len(parts) > 2 and parts[0] == "lib" else None
                if (abi and abi != "arm64-v8a") or signature_entry(entry.filename):
                    continue
                # Use streaming copy to avoid loading large native libraries into memory.
                with original.open(entry) as src, slim.open(entry, "w") as dst:
                    shutil.copyfileobj(src, dst)


if __name__ == "__main__":
    package(Path(sys.argv[1]), Path(sys.argv[2]))
