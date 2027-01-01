#!/usr/bin/env python3
"""Read SDK requirements from the exact upstream revision's Dockerfile."""
import re
import sys
from pathlib import Path


def versions(dockerfile):
    text = dockerfile.read_text()
    def env(key):
        match = re.search(rf"^ENV {key}=([0-9.]+)\s*$", text, re.M)
        if not match:
            raise ValueError(f"Missing upstream Dockerfile ENV {key}")
        return match[1]
    java = re.search(r"^FROM gradle:[^\s]+-jdk(\d+)\s*$", text, re.M)
    cmake = re.search(r'"cmake;([0-9.]+)"', text)
    if not java or not cmake:
        raise ValueError("Missing upstream JDK or CMake version")
    return dict(java=java[1], sdk=env("ANDROID_VERSION"),
                build_tools=env("ANDROID_BUILD_TOOLS_VERSION"),
                ndk=env("ANDROID_NDK_VERSION"), cmake=cmake[1])


if __name__ == "__main__":
    for key, value in versions(Path(sys.argv[1])).items():
        print(f"{key}={value}")
