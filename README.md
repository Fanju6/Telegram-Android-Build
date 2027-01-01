# Telegram Android Build

Unofficial automated builds of the open-source [Telegram Android client](https://github.com/TelegramMessenger/Telegram-Android).

This repository is not affiliated with or endorsed by Telegram. The build preserves the upstream Standalone application ID, name and launcher icons, but uses an independent signing certificate and application credentials. It is an unofficial build, not an official Telegram release.

## 构建与下载

在 [Actions](https://github.com/Fanju6/Telegram-Android-Build/actions/workflows/build.yml) 选择 **Run workflow**。默认使用 Stable、API 37，关闭发布。成功后从 Summary 下载签名的 `Telegram-*.apk`，保留 7 天。以 `unsigned-internal-` 开头的压缩包仅用于隔离签名，保留 1 天。

- **Stable** 每 6 小时检查 master 最近的版本更新提交。**Nightly** 每天检查最新提交，定时任务跳过与 Stable 相同的源码。只有设置 `AUTO_RELEASE=true` 才启用定时发布。
- 只编译 ARM64，关闭 R8 和资源裁剪，保持非 Debug。检查 ABI、关键 DEX 类名、包名、名称、目标 SDK、对齐与签名。包名为 `org.telegram.messenger.web`，自签名无法覆盖同包名官方版。
- Standalone 默认 compileSdk / targetSdk 37，可手动选 36。核心库跟随上游 SDK 36，兼容旧指纹接口。使用 Build Tools 37.0.0，JDK、NDK、CMake、AGP 跟随上游。Gradle 和依赖的定向更新见 [optimize.py](scripts/optimize.py)。
- Gradle 缓存依赖，ccache 复用 ARM64 原生编译结果，命中统计见 Summary。签名在独立任务中执行。所有 Actions 固定到完整提交 SHA，版本号见行尾注释。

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
