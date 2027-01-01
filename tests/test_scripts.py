import base64
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from prepare import prepare, APP_ID, PACKAGE  # noqa: E402
from toolchain import versions  # noqa: E402
spec = importlib.util.spec_from_file_location("package_apks", ROOT / "scripts/package-apks.py")
pkg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pkg)


class ScriptsTest(unittest.TestCase):
    def test_configure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {
                "gradle.properties": "APP_PACKAGE=org.telegram.messenger\n",
                "TMessagesProj_AppStandalone/build.gradle": 'applicationIdSuffix ".web"\nsigningConfig signingConfigs.release\n',
                "Dockerfile": "assembleAfatStandalone",
                "TMessagesProj/src/main/java/org/telegram/messenger/BuildVars.java": '''
                    public static int APP_ID = 4;
                    public static String APP_HASH = "dummy";
                    public static boolean CHECK_UPDATES = true;
                    public static boolean SUPPORTS_PASSKEYS = true;
                    public static boolean SUPPORTS_FPNV = true;
                    public static String SAFETYNET_KEY = "dummy";
                    public static String GOOGLE_AUTH_CLIENT_ID = "dummy";
                ''',
                "TMessagesProj/config/release/AndroidManifest_standalone.xml": '<application android:icon="@mipmap/old" android:label="@string/AppName" />',
                "TMessagesProj/src/main/AndroidManifest.xml": '<application android:icon="@mipmap/old" />',
            }
            for name, content in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            firebase = base64.b64encode(json.dumps({"client": [{
                "client_info": {"android_client_info": {"package_name": APP_ID}},
                "api_key": [{"current_key": "fake-key"}]
            }]}).encode()).decode()
            prepare(root, "123456", "a" * 32, firebase)
            self.assertEqual(PACKAGE, "org.telegram.messenger")
            self.assertEqual(APP_ID, "org.telegram.messenger.web")
            self.assertEqual((root / "gradle.properties").read_text(), files["gradle.properties"])
            self.assertIn("signingConfig null", (root / "TMessagesProj_AppStandalone/build.gradle").read_text())
            text = (root / "TMessagesProj/src/main/java/org/telegram/messenger/BuildVars.java").read_text()
            self.assertIn("SUPPORTS_PASSKEYS = false", text)
            self.assertIn("CHECK_UPDATES = false", text)
            self.assertIn("APP_ID = 123456", text)
            for manifest in ("TMessagesProj/config/release/AndroidManifest_standalone.xml", "TMessagesProj/src/main/AndroidManifest.xml"):
                self.assertEqual((root / manifest).read_text(), files[manifest])
            self.assertFalse((root / "TMessagesProj/src/main/res/drawable/tg_build_icon.xml").exists())
            self.assertTrue((root / "TMessagesProj/google-services.json").is_file())
            with self.assertRaises(ValueError):
                prepare(root, "4", "a" * 32, firebase)

    def test_toolchain(self):
        with tempfile.TemporaryDirectory() as directory:
            dockerfile = Path(directory) / "Dockerfile"
            dockerfile.write_text('FROM gradle:9.9.2-jdk17\nENV ANDROID_VERSION=36\nENV ANDROID_BUILD_TOOLS_VERSION=36.0.0\nENV ANDROID_NDK_VERSION=27.2.12479018\nRUN sdkmanager "cmake;3.22.1"\n')
            self.assertEqual(versions(dockerfile), {"java": "17", "sdk": "36", "build_tools": "36.0.0", "ndk": "27.2.12479018", "cmake": "3.22.1"})

    def test_abi_packaging(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.apk"
            with ZipFile(source, "w") as apk:
                apk.writestr("classes.dex", b"dex")
                apk.writestr("META-INF/CERT.RSA", b"old sig")
                for abi in pkg.ABIS:
                    apk.writestr(f"lib/{abi}/libtest.so", b"native")
            pkg.package(source, root / "out")
            with ZipFile(root / "out/arm64.apk") as apk:
                self.assertEqual(set(apk.namelist()), {"classes.dex", "lib/arm64-v8a/libtest.so"})
            self.assertEqual((root / "out/universal.apk").read_bytes(), source.read_bytes())


if __name__ == "__main__":
    unittest.main()
