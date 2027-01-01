# Telegram Android Build

Unofficial automated builds of the open-source [Telegram Android client](https://github.com/TelegramMessenger/Telegram-Android).

This repository is not affiliated with or endorsed by Telegram. The build preserves the upstream Standalone application ID, name and launcher icons, but uses an independent signing certificate and application credentials. It is an unofficial build, not an official Telegram release.

## 构建与发布

- **Stable**：每 6 小时检查上游 master 最近的版本更新提交（`update to X.Y.Z (CODE)`）。这是源码版本候选，不代表已在 Google Play 或官网正式发布；上游 GitHub Release/Tag 已长期未更新。
- **Nightly**：每日检查 master HEAD；若与 Stable 相同则跳过自动构建。
- 两个通道均可在 [Actions](https://github.com/Fanju6/Telegram-Android-Build/actions) 手动触发；同一源码的已发布版本自动跳过。
- 官网 Standalone 构建目标：`:TMessagesProj_AppStandalone:assembleAfatStandalone`。输出 Universal（四架构）与 ARM64 精简 APK；二者使用同一包名、版本号和签名。
- 使用上游 Dockerfile 的 JDK、SDK、NDK、CMake 版本和 Gradle Wrapper。构建与最终签名分离，私钥不交给上游 Gradle。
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

先在 Actions → **Build Telegram Android** → Run workflow 选择 stable，关闭 publish，完成一次构建和签名验证。也可向 main 分支提交对 `.github/build-request` 的修改，触发一次 Stable 测试构建（不发布 Release）；其他普通提交不会触发完整编译。GitHub Actions artifacts 中的测试 APK 不等于正式 Release。
确认可正常安装、登录、发送消息、接收通知、启动和切换网络。保留上游商标及图标的构建用于个人验证；公开分发前请确认拥有所需商标和图标使用许可，并明确标明非官方构建。公开仓库的 Actions artifacts 也可能被其他用户下载，自用建议使用私有仓库。若具备相应许可并已完成测试，再手动触发并选择 publish。
最后在 Settings → Secrets and variables → Actions → Variables 创建 `AUTO_RELEASE` = `true`，开启无人值守定时发布。默认不自动发布，避免未配置或未经测试时发布 APK。

## 下载与源码

[Releases](https://github.com/Fanju6/Telegram-Android-Build/releases) 提供签名 APK 与校验信息。相同签名、相同包名下 ARM64 和 Universal 可互相覆盖；Stable/Nightly 之间版本号倒退时 Android 会阻止降级。

完整源代码随发布附带分卷 `upstream-source.tar.gz.part-*`，包含对应上游源码与递归子模块，以及 `build-recipe.tar.gz`（本项目的确切构建脚本）。解包：

```bash
mkdir -p upstream builder
cat upstream-source.tar.gz.part-* | tar -xz -C upstream
tar -xzf build-recipe.tar.gz -C builder
```

为了不公开仓库 Secrets，源代码快照在注入客户端配置之前创建。使用自己的 API / Firebase 配置与脚本可以生成对应修改后的源码；签名私钥不公开。版本、源码提交和子模块记录见各 Release。源码可按上游适用许可证使用；本项目构建脚本采用 GPL-2.0-or-later。

上游要求第三方客户端使用自己的 API ID、明确标识非官方身份，并避免使用其标准图标；参见 [官方编译说明](https://github.com/TelegramMessenger/Telegram-Android#creating-your-telegram-application)、[Telegram API](https://core.telegram.org/api)、[可复现构建](https://core.telegram.org/reproducible-builds)。本项目保留上游功能，关闭官方更新入口、Passkeys 和 FPNV 支持，保留原始 `APP_PACKAGE`、Standalone `.web` 后缀、应用名称和 Launcher 图标。
