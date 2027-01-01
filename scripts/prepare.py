#!/usr/bin/env python3
"""Configure an upstream checkout for the original Standalone application identity."""
import base64
import json
import os
import re
import sys
from pathlib import Path

PACKAGE = "org.telegram.messenger"
APP_ID = PACKAGE + ".web"


def replace_one(text, pattern, replacement, label):
    text, count = re.subn(pattern, lambda _: replacement, text, flags=re.M)
    if count != 1:
        raise ValueError(f"Upstream format changed: expected one {label}, found {count}")
    return text


def validate_config(api_id, api_hash, firebase, maps_key=""):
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

    return config, oauth


def prepare(root, api_id, api_hash, firebase, maps_key=""):
    config, oauth = validate_config(api_id, api_hash, firebase, maps_key)
    prefs = root / "gradle.properties"
    text = prefs.read_text()
    if re.findall(r"^APP_PACKAGE=([^\r\n]+)$", text, re.M) != [PACKAGE]:
        raise ValueError("Upstream APP_PACKAGE changed; review the original package")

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

    # Preserve upstream launcher labels, icons and aliases; only replace the Maps credential.
    app_manifest = root / "TMessagesProj/config/release/AndroidManifest_standalone.xml"
    base_manifest = root / "TMessagesProj/src/main/AndroidManifest.xml"
    for manifest in (app_manifest, base_manifest):
        text = manifest.read_text()
        text = re.sub(r'(android:name="com.google.android.maps.v2.API_KEY"\s+android:value=")[^"]*',
                      lambda m: m[1] + maps_key, text)
        manifest.write_text(text)
    print(f"Configured original Standalone package {APP_ID}")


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
