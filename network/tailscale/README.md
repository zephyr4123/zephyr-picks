# Tailscale

把自己的几台设备连成一张私有网络，在哪都能直接互相访问。我主要拿它配合 [Rex](../../terminals/rex/)：在手机、iPad 上接着用 Mac 上正在跑的终端和 Claude Code。

## 安装

不用装 Tailscale App：Rex 的 Mac 版和 iOS 版都自带 Tailscale，在 Rex 里登录就行。只需要一个 Tailscale 账号，免费，可以直接用 Google、GitHub、Apple 或 Microsoft 账号登录。

自带的 Tailscale 只管 Rex 自己的连接，不接管系统网络、不占 VPN 位置，和 Clash 这类代理可以同时开。

## 配置

### 账号（一次性）

打开 <https://login.tailscale.com/admin/dns>：

- **MagicDNS**：保持开启（新账号一般默认开）。
- **HTTPS Certificates**：点 Enable HTTPS。

Rex 靠 HTTPS 证书给 Mac 生成 `https://<设备名>.<tailnet>.ts.net` 这样的地址。没开时 Rex 会报 `HTTPS certificates are off for this tailnet`。

### 和 Clash Verge 共存（开了 TUN + fake-ip 时必做）

**症状**：在 Rex 里点 Sign in 后，一直停在 "Preparing to sign in…"。

**原因**：Clash 的 fake-ip 会把域名解析成 `198.18.x.x` 的假地址，再由它转发；Tailscale 联网时却绕开 Clash、直接从 Wi-Fi 出去，拿着假地址连不上。

**解决**：让 Tailscale 的域名返回真实地址，其余域名不变，Claude Code 等照常走代理。

1. 把 [`clash-verge-script.js`](clash-verge-script.js) 的内容放进 Clash Verge 的全局扩展脚本：在 Clash Verge「订阅」页里编辑，或直接改 `~/Library/Application Support/io.github.clash-verge-rev.clash-verge-rev/profiles/Script.js`。全局脚本还是空模板的话整个替换；已经写过的，把 `if (config.dns) { … }` 那段并进现有的 `main` 里。
2. 在「订阅」页点右上角的 🔥（重新激活订阅），或重启 Clash Verge，让配置生效。

## 验证

```sh
dscacheutil -q host -a name controlplane.tailscale.com
```

`ip_address` 不是 `198.18.` 开头，说明共存设置已生效（没开 Clash 的可跳过这条）。Rex 那边是否连上，见 [Rex 的验证](../../terminals/rex/#验证)。
