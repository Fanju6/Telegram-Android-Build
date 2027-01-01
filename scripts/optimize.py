#!/usr/bin/env python3
"""Apply the ARM64, unobfuscated build profile without changing app identity."""
import argparse
import re
from pathlib import Path

from prepare import replace_one

GRADLE_VERSION = "9.9.4"
GRADLE_SHA256 = "b2e9488498a2495d12f499d55c9a16fc48b1961ef051d384e13276e333de9f9b"
DEPENDENCIES = (
    ("androidx.core:core", "1.16.0", "1.17.0"),
    ("androidx.exifinterface:exifinterface", "1.3.6", "1.4.2"),
    ("com.google.code.gson:gson", "2.11.0", "2.13.2"),
)


def optimize(root, target_sdk=37, build_tools="37.0.0"):
    if target_sdk not in (36, 37):
        raise ValueError("Target SDK must be 36 or 37")
    if not re.fullmatch(r"\d+\.\d+\.\d+", build_tools):
        raise ValueError("Invalid Build Tools version")

    core = root / "TMessagesProj/build.gradle"
    app = root / "TMessagesProj_AppStandalone/build.gradle"
    for path in (core, app):
        text = path.read_text()
        # Do not silently downgrade a future upstream SDK.
        sdk = re.findall(r"^\s*compileSdk\s+(\d+)\s*$", text, re.M)
        if len(sdk) != 1 or int(sdk[0]) > 37:
            raise ValueError(f"Review changed compileSdk in {path.name}")
        # Android 17 removed FingerprintManager from android.jar. The core
        # library still directly uses it for legacy biometric authentication.
        # Preserve its upstream compile SDK; only raise the APK module's SDK.
        compile_sdk = int(sdk[0]) if path == core else max(int(sdk[0]), target_sdk)
        if path == app:
            text = replace_one(text, r"(?m)(?<=compileSdk )\d+\b", str(compile_sdk), "compileSdk")
        print(f"{path.parent.name}: compileSdk={compile_sdk}")
        text = replace_one(text, r"(?<=buildToolsVersion ')[0-9.]+(?=')", build_tools, "Build Tools")
        for dependency, old, new in DEPENDENCIES:
            previous = f"{dependency}:{old}"
            if previous in text:
                text = text.replace(previous, f"{dependency}:{new}")
                print(f"{path.parent.name}: {dependency} {old} -> {new}")
        if path == core:
            text = replace_one(
                text, r"defaultConfig\s*\{\s*minSdk\s+23\b",
                'defaultConfig {\n        minSdk 23\n        ndk { abiFilters "arm64-v8a" }',
                "core defaultConfig ABI filter",
            )
        else:
            text = replace_one(text, r"(?<=targetSdk )\d+\b", str(target_sdk), "targetSdk")
            text = replace_one(text, r"\bminifyEnabled\s+true\b", "minifyEnabled false", "standalone R8 configuration")
            text = replace_one(text, r"\bshrinkResources\s+true\b", "shrinkResources false", "standalone resource shrinking")
            text = replace_one(
                text, r'abiFilters "armeabi-v7a", "arm64-v8a", "x86", "x86_64"',
                'abiFilters "arm64-v8a"', "standalone ABI filter",
            )
        path.write_text(text)

    wrapper = root / "gradle/wrapper/gradle-wrapper.properties"
    text = wrapper.read_text()
    match = re.search(r"gradle-(9\.9\.[23])-bin\.zip", text)
    if match:
        text = text.replace(match[0], f"gradle-{GRADLE_VERSION}-bin.zip")
        text = re.sub(r"^distributionSha256Sum=.*\n?", "", text, flags=re.M)
        text = text.rstrip() + f"\ndistributionSha256Sum={GRADLE_SHA256}\n"
        wrapper.write_text(text)
        print(f"Gradle {match[1]} -> {GRADLE_VERSION} (SHA-256 pinned)")
    print(f"ARM64 only, R8 disabled, targetSdk={target_sdk}, buildTools={build_tools}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--target-sdk", type=int, default=37)
    parser.add_argument("--build-tools", default="37.0.0")
    args = parser.parse_args()
    optimize(args.root, args.target_sdk, args.build_tools)
