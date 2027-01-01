#!/usr/bin/env python3
"""Configure an upstream checkout for the independent Standalone build."""
import base64
import json
import os
import re
import sys
from pathlib import Path

PACKAGE = "io.github.fanju6.telegrambuild"
APP_ID = PACKAGE + ".web"
NAME = "TG Build (Unofficial)"

ICON = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp" android:height="108dp"
    android:viewportWidth="108" android:viewportHeight="108">
    <path android:fillColor="#144E51" android:pathData="M0,0h108v108h-108z"/>
    <path android:fillColor="#A6EACB" android:pathData="M22,31h64v39h-35l-17,12v-12h-12z"/>
    <path android:fillColor="#144E51" android:pathData="M34,42h40v6h-40zM34,55h28v6h-28z"/>
</vector>
"""


def replace_one(text, pattern, replacement, label):
    text, count = re.subn(pattern, lambda _: replacement, text, flags=re.M)
    if count != 1:
        raise ValueError(f"Upstream format changed: expected one {label}, found {count}")
    return text


def prepare(root, api_id, api_hash, firebase, maps_key=""):
    if not re.fullmatch(r"[1-9][0-9]{0,9}", api_id) or int(api_id) > 2147483647 or api_id == "4":
        raise ValueError("TELEGRAM_API_ID must be your own positive Telegram application ID")
    if not re.fullmatch(r"[a-fA-F0-9]{32}", api_hash):
        raise ValueError("TELEGRAM_API_HASH must have 32 hexadecimal characters")
    if maps_key and not re.fullmatch(r"[A-Za-z0-9_-]+", maps_key):
        raise ValueError("Invalid MAPS_API_KEY")
    config = json.loads(base64.b64decode(firebase, validate=True))
    clients = [c for c in config["client"]
               if c["client_info"]["android_client_info"]["package_name"] == APP_ID]
    if len(clients) != 1:
        raise ValueError(f"Firebase must contain an Android app for {APP_ID}")
    client = clients[0]
    if not client.get("api_key") or not client["api_key"][0].get("current_key"):
        raise ValueError("Firebase client configuration is missing its API key")
    oauth = next((c["client_id"] for c in client.get("oauth_client", [])
                  if c.get("client_type") == 3), "")
    if oauth and not re.fullmatch(r"[A-Za-z0-9_.-]+", oauth):
        raise ValueError("Invalid Firebase OAuth client ID")

    prefs = root / "gradle.properties"
    text = prefs.read_text()
    text = replace_one(text, r"^APP_PACKAGE=.*$", "APP_PACKAGE=" + PACKAGE, "APP_PACKAGE")
    prefs.write_text(text)

    standalone = root / "TMessagesProj_AppStandalone/build.gradle"
    text = standalone.read_text()
    if not re.search(r'applicationIdSuffix\s+["\']\.web["\']', text):
        raise ValueError("Upstream Standalone applicationIdSuffix changed; review the package")
    text = replace_one(text, r"\bsigningConfig\s+signingConfigs\.release\b",
                       "signingConfig null", "Standalone signing configuration")
    standalone.write_text(text)
    if "assembleAfatStandalone" not in (root / "Dockerfile").read_text():
        raise ValueError("Upstream Standalone task changed; review build workflow")

    path = root / "TMessagesProj/src/main/java/org/telegram/messenger/BuildVars.java"
    text = path.read_text()
    text = replace_one(text, r"\bAPP_ID\s*=\s*\d+\s*;", f"APP_ID = {api_id};", "APP_ID")
    text = replace_one(text, r'\bAPP_HASH\s*=\s*"[^"]*"\s*;', f'APP_HASH = "{api_hash}";', "APP_HASH")
    for key in ("CHECK_UPDATES", "SUPPORTS_PASSKEYS", "SUPPORTS_FPNV"):
        text = replace_one(text, rf"\b{key}\s*=\s*(true|false)\s*;", f"{key} = false;", key)
    text = replace_one(text, r'\bSAFETYNET_KEY\s*=\s*"[^"]*"\s*;', 'SAFETYNET_KEY = "";', "SAFETYNET_KEY")
    text = replace_one(text, r'\bGOOGLE_AUTH_CLIENT_ID\s*=\s*"[^"]*"\s*;',
                       f'GOOGLE_AUTH_CLIENT_ID = "{oauth}";', "GOOGLE_AUTH_CLIENT_ID")
    path.write_text(text)

    # Both modules apply the Google Services plugin.
    for module in ("TMessagesProj", "TMessagesProj_AppStandalone"):
        (root / module / "google-services.json").write_text(json.dumps(config, indent=2) + "\n")

    # Distinct app name and icon in the Android launcher, including icon aliases.
    app_manifest = root / "TMessagesProj/config/release/AndroidManifest_standalone.xml"
    base_manifest = root / "TMessagesProj/src/main/AndroidManifest.xml"
    for manifest in (app_manifest, base_manifest):
        text = manifest.read_text()
        text = re.sub(r'(android:(?:icon|roundIcon)=")@(?:mipmap|drawable)/[^"]+',
                      r'\g<1>@drawable/tg_build_icon', text)
        text = re.sub(r'(android:label=")@string/AppName"', r'\g<1>' + NAME + '"', text)
        text = re.sub(r'(android:name="com.google.android.maps.v2.API_KEY"\s+android:value=")[^"]*',
                      lambda m: m[1] + maps_key, text)
        manifest.write_text(text)
    if f'android:label="{NAME}"' not in app_manifest.read_text():
        raise ValueError("Standalone launcher label changed; review branding")
    icon = root / "TMessagesProj/src/main/res/drawable/tg_build_icon.xml"
    icon.parent.mkdir(parents=True, exist_ok=True)
    icon.write_text(ICON)
    print(f"Configured independent package {APP_ID}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: prepare.py UPSTREAM_DIRECTORY")
    try:
        prepare(Path(sys.argv[1]), os.environ["TELEGRAM_API_ID"],
                os.environ["TELEGRAM_API_HASH"], os.environ["GOOGLE_SERVICES_BASE64"],
                os.environ.get("MAPS_API_KEY", ""))
    except (ValueError, KeyError, OSError) as exc:
        # Avoid printing credential content in case the input is malformed.
        if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError)):
            raise SystemExit("Invalid Firebase JSON") from None
        raise SystemExit(str(exc)) from None
