import base64
import importlib.util
import json
import sys
import struct
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from prepare import prepare, APP_ID, PACKAGE  # noqa: E402
from optimize import optimize, GRADLE_SHA256  # noqa: E402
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

    def test_optimize(self):
        for target in (36, 37):
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                core = root / "TMessagesProj/build.gradle"
                app = root / "TMessagesProj_AppStandalone/build.gradle"
                wrapper = root / "gradle/wrapper/gradle-wrapper.properties"
                for p in (core, app, wrapper):
                    p.parent.mkdir(parents=True, exist_ok=True)
                core.write_text("""implementation 'androidx.core:core:1.16.0'
implementation 'androidx.exifinterface:exifinterface:1.3.6'
implementation 'com.google.code.gson:gson:2.11.0'
android {
    compileSdk 36
    buildToolsVersion '36.0.0'
    defaultConfig {
        minSdk 23
    }
}""")
                app.write_text("""implementation 'androidx.core:core:1.16.0'
android {
    compileSdk 36
    buildToolsVersion '36.0.0'
    standalone {
        debuggable false
        applicationIdSuffix ".web"
        minifyEnabled true
        shrinkResources true
    }
    afat {
        ndk {
            abiFilters "armeabi-v7a", "arm64-v8a", "x86", "x86_64"
        }
    }
    defaultConfig {
        minSdk 23
        targetSdk 36
    }
}""")
                wrapper.write_text("distributionUrl=https\\://services.gradle.org/distributions/gradle-9.9.2-bin.zip\n")
                optimize(root, target)
                self.assertIn("compileSdk 36", core.read_text())
                self.assertNotIn("compileSdk 37", core.read_text())
                self.assertIn('abiFilters "arm64-v8a"', core.read_text())
                self.assertIn("core:1.17.0", core.read_text())
                self.assertIn("exifinterface:1.4.2", core.read_text())
                self.assertIn("gson:2.13.2", core.read_text())
                for expected in (f"compileSdk {target}", f"targetSdk {target}", "minifyEnabled false",
                                 "shrinkResources false", 'abiFilters "arm64-v8a"',
                                 'applicationIdSuffix ".web"', "debuggable false"):
                    self.assertIn(expected, app.read_text())
                self.assertNotIn("armeabi-v7a", app.read_text())
                self.assertIn("gradle-9.9.4-bin.zip", wrapper.read_text())
                self.assertIn(GRADLE_SHA256, wrapper.read_text())

    @staticmethod
    def dex_fixture(names):
        # Minimal DEX tables used by the class-definition checker.
        n = len(names)
        strings, types, classes = 112, 112 + 4*n, 112 + 8*n
        dex = bytearray(classes + 32*n)
        dex[:8] = b"dex\n039\0"
        struct.pack_into("<IIII", dex, 56, n, strings, n, types)
        struct.pack_into("<II", dex, 96, n, classes)
        for i, name in enumerate(names):
            struct.pack_into("<I", dex, strings+4*i, len(dex))
            struct.pack_into("<I", dex, types+4*i, i)
            struct.pack_into("<I", dex, classes+32*i, i)
            dex.extend(bytes([len(name)]) + name + b"\0")
        return bytes(dex)

    def test_abi_packaging(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.apk"
            with ZipFile(source, "w") as apk:
                apk.writestr("classes.dex", self.dex_fixture(sorted(pkg.REQUIRED_CLASSES)))
                apk.writestr("lib/arm64-v8a/libtest.so", b"native")
            pkg.package(source, root / "out")
            self.assertEqual((root / "out/arm64.apk").read_bytes(), source.read_bytes())
            self.assertFalse((root / "out/universal.apk").exists())
            with ZipFile(source, "a") as apk:
                apk.writestr("lib/x86/libtest.so", b"native")
            with self.assertRaisesRegex(ValueError, "ABI"):
                pkg.package(source, root / "out")

    def test_missing_classes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.apk"
            with ZipFile(source, "w") as apk:
                apk.writestr("classes.dex", self.dex_fixture([b"Lx/a;"]))
                apk.writestr("lib/arm64-v8a/libtest.so", b"native")
            with self.assertRaisesRegex(ValueError, "class definitions"):
                pkg.package(source, root / "out")


if __name__ == "__main__":
    unittest.main()
