#!/usr/bin/env bash
set -euo pipefail
for name in TELEGRAM_API_ID TELEGRAM_API_HASH GOOGLE_SERVICES_BASE64 KEYSTORE_BASE64 KEY_ALIAS STORE_PASSWORD KEY_PASSWORD; do
  [[ -n "${!name}" ]] || { echo "::error::Missing required secret $name"; exit 1; }
done
python3 - <<'PY'
import os
from scripts.prepare import validate_config
try:
    validate_config(os.environ["TELEGRAM_API_ID"], os.environ["TELEGRAM_API_HASH"],
                    os.environ["GOOGLE_SERVICES_BASE64"])
except (ValueError, KeyError, TypeError, IndexError):
    raise SystemExit("Check Telegram API credentials and Firebase configuration") from None
print("Telegram API and Firebase configuration format verified.")
PY
umask 077
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
if ! printf '%s' "$KEYSTORE_BASE64" | base64 -d > "$temp/release.keystore"; then
  echo "::error::KEYSTORE_BASE64 is not valid Base64"
  exit 1
fi
if ! keytool -list -keystore "$temp/release.keystore" -alias "$KEY_ALIAS" -storepass:env STORE_PASSWORD > "$temp/verification.txt" 2>&1; then
  echo "::error::Signing keystore could not be opened; check KEYSTORE_BASE64, KEY_ALIAS and STORE_PASSWORD"
  exit 1
fi
if ! grep -q PrivateKeyEntry "$temp/verification.txt"; then
  echo "::error::KEY_ALIAS does not identify a private key entry"
  exit 1
fi
echo "Signing keystore and alias verified."
