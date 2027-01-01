# Telegram Android Build

Unofficial automated builds of the open-source [Telegram Android client](https://github.com/TelegramMessenger/Telegram-Android).

This repository is not affiliated with or endorsed by Telegram. The build preserves the upstream Standalone application ID, name and launcher icons, but uses an independent signing certificate and application credentials. It is an unofficial build, not an official Telegram release.

## 构建与发布

- **Stable**：每 6 小时检查上游 master 最近的版本更新提交（`update to X.Y.Z (CODE)`）。这是源码版本候选，不代表已在 Google Play 或官网正式发布；上游 GitHub Release/Tag 已长期未更新。
- **Nightly**：每日检查 master HEAD；若与 Stable 相同则跳过自动构建。
- 两个通道均可在 [Actions](https://github.com/Fanju6/Telegram-Android-Build/actions) 手动触发；同一源码的已发布版本自动跳过。
- 官网 Standalone 构建目标：`:TMessagesProj_AppStandalone:assembleAfatStandalone`。仅在 Gradle/NDK 阶段编译 ARM64（`arm64-v8a`），仅产出一个 APK，不再构建 Universal。禁用 R8 混淆、代码压缩、优化和资源压缩，保留上游 Java/Kotlin 类名，便于 Xposed/LSPosed 模块 Hook。仍为非 Debug 构建。
- 使用 Android 17（Standalone APK 模块的 compileSdk 37、默认 targetSdk 37）、Build Tools 37.0.0。核心库保留上游 compileSdk（当前为 36），因为 Android 17 SDK 的 android.jar 不再提供旧版 FingerprintManager，而核心库的指纹认证代码仍使用它。可手动选择 targetSdk 36（当前 APK 模块也使用 compileSdk 36）以兼容依赖反射的 Xposed 插件。Gradle 9.9.2/9.9.3 更新至 9.9.4（校验官方 SHA-256）；保留上游 AGP、JDK、NDK、CMake 与最低 API 23。升级 AndroidX Core 1.17.0、ExifInterface 1.4.2、Gson 2.13.2（仅替换对应旧版，避免覆盖未来上游新版本）。构建与最终签名分离，私钥不交给上游 Gradle。
- Release 包含签名验证、SHA256、版本、构建 SHA、子模块 SHA、变更信息及对应源码和构建脚本。软件未经官方签名，不可覆盖同包名官方版或使用官方签名专属功能。官网 Standalone 版的最终包名为 `org.telegram.messenger.web`，不同于 Google Play 版的 `org.telegram.messenger`。

## 首次配置

### 1. Telegram API

访问 <https://my.telegram.org/apps> 申请自己的 API ID 和 API Hash。不使用官方占位参数。

### 2. Firebase

在自己的 [Firebase Console](https://console.firebase.google.com/) 项目中添加 Android 应用，包名必须是：

```
org.telegram.messenger.web
```

下载 `google-services.json`。它将替换上游核心模块和 Standalone 模块的占位配置。若使用 Google 地图，另配置适用于该包名与签名的 Maps API key。注意 Android 客户端内嵌的配置可从 APK 提取；不要放服务账号密钥或其他服务器凭据。自定义 Firebase 项目不保证 Telegram 官方 FCM 推送、Google 登录或其他官方专属功能可用，需真机测试。

### 3. 签名

使用本地 JDK（Fedora 可安装 `java-17-openjdk-devel`）生成自己的密钥并安全备份：

```bash
keytool -genkeypair -storetype PKCS12 -keystore release.p12 \
  -alias telegram -keyalg RSA -keysize 4096 -validity 36500
```

PKCS12 的密钥密码通常与存储密码一致。长期保留同一个证书才能进行覆盖升级。不要提交密钥文件。

### 4. GitHub Actions Secrets

进入 [Settings → Secrets and variables → Actions](https://github.com/Fanju6/Telegram-Android-Build/settings/secrets/actions) 创建以下 **Repository secrets**：

| Secret | Value |
| --- | --- |
| `TELEGRAM_API_ID` | 自己申请的 API ID |
| `TELEGRAM_API_HASH` | 自己申请的 API Hash |
| `GOOGLE_SERVICES_BASE64` | `base64 -w 0 google-services.json` 的输出 |
| `KEYSTORE_BASE64` | `base64 -w 0 release.p12` 的输出 |
| `KEY_ALIAS` | `telegram` 或实际别名 |
| `STORE_PASSWORD` | 密钥库密码 |
| `KEY_PASSWORD` | 私钥密码 |
| `MAPS_API_KEY` | 可选，自己的 Google Maps API key |

请不要把密钥发到聊天、Issues 或提交历史。API ID/Hash 与 Firebase 客户端配置会编译进 APK，并非可保密的服务器端凭据。

### 5. 验证与开启发布

先在 Actions → **Build Telegram Android** → Run workflow 选择 stable、target_sdk 37（若 Xposed 兼容有问题则选 36），关闭 publish，完成一次构建和签名验证。也可向 main 分支提交对 `.github/build-request` 的修改，触发一次 Stable 测试构建（不发布 Release）；其他普通提交不会触发完整编译。GitHub Actions artifacts 中的测试 APK 不等于正式 Release。
确认可正常安装、登录、发送消息、接收通知、启动和切换网络。保留上游商标及图标的构建用于个人验证；公开分发前请确认拥有所需商标和图标使用许可，并明确标明非官方构建。公开仓库的 Actions artifacts 也可能被其他用户下载，自用建议使用私有仓库。若具备相应许可并已完成测试，再手动触发并选择 publish。
最后在 Settings → Secrets and variables → Actions → Variables 创建 `AUTO_RELEASE` = `true`，开启无人值守定时发布。默认不自动发布，避免未配置或未经测试时发布 APK。

## 下载与源码

[Releases](https://github.com/Fanju6/Telegram-Android-Build/releases) 提供签名 APK 与校验信息。同一签名、同一包名且版本号不低于已安装版本时，可覆盖安装之前的构建；Stable/Nightly 之间版本号倒退时 Android 会阻止降级。

完整源代码随发布附带分卷 `upstream-source.tar.gz.part-*`，包含对应上游源码与递归子模块，以及 `build-recipe.tar.gz`（本项目的确切构建脚本）。解包：

```bash
mkdir -p upstream builder
cat upstream-source.tar.gz.part-* | tar -xz -C upstream
tar -xzf build-recipe.tar.gz -C builder
```

为了不公开仓库 Secrets，源代码快照在注入客户端配置之前创建。先运行 `python3 builder/scripts/optimize.py upstream --target-sdk 37`（或以 build-info.txt 所记目标版本为准），再使用自己的 API / Firebase 配置和 prepare.py 脚本可生成对应修改后的源码；签名私钥不公开。版本、源码提交和子模块记录见各 Release。源码可按上游适用许可证使用；本项目构建脚本采用 GPL-2.0-or-later。

上游要求第三方客户端使用自己的 API ID、明确标识非官方身份，并避免使用其标准图标；参见 [官方编译说明](https://github.com/TelegramMessenger/Telegram-Android#creating-your-telegram-application)、[Telegram API](https://core.telegram.org/api)、[可复现构建](https://core.telegram.org/reproducible-builds)。本项目保留上游功能，关闭官方更新入口、Passkeys 和 FPNV 支持，保留原始 `APP_PACKAGE`、Standalone `.web` 后缀、应用名称和 Launcher 图标。
