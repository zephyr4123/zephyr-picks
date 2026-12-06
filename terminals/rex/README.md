# Rex

终端。Ghostty 作者 Mitchell Hashimoto 的公司 Superlogical 出品，用的是 Ghostty 的渲染内核，自带 tmux 那样的会话常驻。闭源，但免费、不收集任何数据。

## 好用在哪

- **侧边栏一眼看清每个 agent**：哪个 Claude Code 跑完了、哪个在等你确认、哪个还在跑，都在侧边栏标出来，点一下就切过去，交互顺手。
- **手机、iPad 接着用**：配合 [Tailscale](../../network/tailscale/)，人不在电脑前也能看 Mac 上正在跑的会话，回应等你的 agent。
- **关掉窗口程序照跑**：会话放在后台服务里，Cmd+Q 关掉窗口、甚至 App 崩溃，都不会打断里面的 Claude Code。

## 安装

Mac 版从官网下载，需要 macOS 15 及以上：<https://www.superlogical.com/rex/download>

Homebrew 上没有。`brew install rex` 装的是另一个同名工具（Rexify，远程执行命令用的），别装错。

iPhone、iPad 版在 App Store 搜 Rex，需要 iOS 26 及以上。

## 依赖

- [Maple Mono NF CN](../../fonts/maple-mono-nf-cn/)：设置里用的字体
- [Tailscale](../../network/tailscale/)：只有手机、iPad 远程连 Mac 时需要

## 配置

字体和配色和 [Ghostty](../ghostty/) 保持一致，字号大一些。Rex 的字体和配色存在 App 设置里，不在配置文件里，所以在设置（`Cmd+,`）里点：

- **字体**：Terminal → Typography，Terminal font 选 `Maple Mono NF CN`，Font size 填 17（Ghostty 是 15，在 Rex 里看着偏小）。用 `Cmd+=` 放大过的标签页会单独记一个字号，不跟默认值走，按 `Cmd+0` 恢复成默认。
- **配色**：Themes → Import Theme，导入同目录 [`themes/`](themes/) 下的两个文件；然后 Light Mode 选 GitHub Light Default、Dark Mode 选 GitHub Dark Default，跟随系统切换。这两个文件复制自 Ghostty 1.4.0 自带的主题（源自 [iTerm2-Color-Schemes](https://github.com/mbadolato/iTerm2-Color-Schemes)，MIT 许可），颜色和 Ghostty 里一模一样。
- **接入 Claude Code**：在 Rex 的终端里执行 `rex skill setup`。之后 Claude Code 能自己开标签页、分屏、读其他面板的输出。
- **手机、iPad**：设置是每台设备各管各的，要在手机上另设。Terminal Font 选 `JetBrains Mono`，Font Size 填 15；Light Theme 选 Lavender Postcard，这是 Rex 自带的浅色紫调主题，不用导入。手机版只能选 Rex 自带的几款字体，没有 Maple Mono，JetBrains Mono 的观感最接近。

### 远程访问（手机、iPad）

先按 [Tailscale](../../network/tailscale/) 设好账号；Mac 上开着 Clash 的 TUN 模式的，也要先做那里的共存设置。

1. **Mac**：设置 → Server → Tailscale → Sign in to Tailscale。Preferred Hostname 起个名字（如 `mac-rex`），**Tags 和 Control Server 留空**（加了 Tags 的设备没有主人，手机会被挡在外面），点 Sign In 后在浏览器里登录。
2. **Mac**：打开 Serve over Tailscale；Limit access to your Tailscale account 保持开启，只让自己账号下的设备连。
3. **手机、iPad**：Rex → Settings → Tailscale，用同一个账号登录。
4. **Mac**：设置 → Server → Pair from Another Device，用手机上的 Rex 扫码。二维码里只有地址、不含凭据，所以第 3 步省不掉。

用的时候 Mac 不能睡眠。手机上的代理 App 照常开；Rex 里的 Use This Device's VPN 保持关闭更流畅（直连 Mac，不绕代理），只在连不上时打开试试。

**用手机前，先在 Mac 上按 Cmd+Q 退出 Rex。** 一个面板同一时间只有一个尺寸，以它的"主人"设备为准。Mac 上的 Rex 开着时，主人是 Mac，手机只能套用 Mac 的宽度，排版会显得很怪，边距也大。Mac 上退出 Rex 后，里面的程序照跑，主人换成手机，画面就按手机的宽度重排。可以在 Rex 的终端里用 `rex block call -b "$REX_BLOCK" size` 查看：`owner` 是当前的主人（为空表示没有设备占着），`columns` 是现在的宽度。

## 注意：Cmd+Q 不会停掉里面的程序

Rex 分成窗口和后台服务两部分。Cmd+Q 只关窗口，后台服务和里面的程序（包括 Claude Code）继续跑，还在消耗额度。

- **停一个任务**：在程序里退出（Claude Code 输入 `/exit`），或关掉它所在的标签页。
- **全部停掉**：执行 `rex server stop`，所有会话里的程序都会结束，包括执行这条命令的终端。下次打开 Rex，标签页布局会恢复，程序重新启动。

## 常用快捷键

| 快捷键 | 作用 |
|---|---|
| `Cmd+K` | 切换会话 |
| `Cmd+T` / `Cmd+N` | 新标签页 / 新会话 |
| `Cmd+D` / `Shift+Cmd+D` | 向右 / 向下分屏 |
| `Cmd+W` / `Opt+Cmd+W` | 关闭面板 / 关闭标签页 |
| `Shift+Cmd+T` | 恢复刚关掉的 |
| `Opt+Cmd+Enter` | 把当前面板弹出成浮动窗口 |
| `Cmd+.` | 显示 / 隐藏 Activity（按状态排好的任务列表） |
| `Shift+Cmd+P` | 命令面板，所有操作和设置都能搜 |

## 验证

在 Rex 的终端里执行：

```sh
rex server status
rex skill status
rex client ls
```

- `rex server status` 能输出 `version` 和 `pid`，说明后台服务正常。设好远程后，还会多一行 `tailscale: running`，下面跟一行 `https:` 地址。
- `rex skill status` 里，Claude Code 的 skill 和 hook 都显示 `current`。
- `rex client ls` 列出连着的 App。手机连上后会多一行 `over tailscale`。
