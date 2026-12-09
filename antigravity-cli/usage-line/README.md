# usage-line（Antigravity CLI）

agy 状态栏脚本：在输入框下方用两行显示当前模型组与另一组的 5h / 7d 用量和重置时刻，以及离自动压缩还有多远。排版与 [Claude Code 的 usage-line](../../claude-code-plugins/usage-line/) 对齐。

来源：自制，源码就在本目录。在 Antigravity CLI 1.5.27 上开发和测试。

```
 Gemini     5h 48%  7d 12%  ctx 3%  |  Claude  5h 33%  7d 17%
AI Pro      19:55   12/16   剩387K  |          20:11   12/16
```

## 显示什么

- **第一行**：当前模型所属额度组的色块（Gemini 蓝、Claude 橙），该组的 5h、7d 用量；`ctx` 是到自动压缩点的进度（压缩点为 100%）；竖线右边是另一组。
  - agy 的额度按模型组计算：Gemini 模型一组，Claude 与 GPT 模型一组，各有 5 小时与每周两个额度，两组互不相通
  - 切换模型后，色块随之切换到对应的组
- **第二行**（灰色，对齐在对应项正下方）：套餐、各额度的重置时刻、离自动压缩还剩多少 token。
  - 重置时刻按本地时间显示：当天写 `19:55`，次日写 `明02:05`，更远写 `12/16`
  - 窗口已过重置时刻、尚无新数据时写「未用」，不显示过时的数字
- **颜色**：用量到 70% 变黄，到 90% 变红；当前组到 90% 再加粗。
- **窄终端**：依次去掉另一组 → 上下文 → 7d → 5h → 套餐。

## 与 Claude Code 版的差异

- **显示重置时刻，不显示倒计时**：agy 只在状态变化时运行状态栏脚本（最多每 300ms 一次），没有定时刷新。空闲时倒计时会停在旧值，时刻不会过时。
- **色块代表额度组，不代表账号**：agy 只有一个登录账号，额度按模型组区分。
- **不显示登录剩余时间**：agy 传给脚本的数据里没有登录到期时间，该位置改为显示套餐。
- **颜色取自终端**：标签灰色使用终端的 ANSI 颜色，随终端主题变化；两组的识别色是固定色。

## 依赖

- **python3**：只用标准库，兼容 macOS 自带的 Python 3.9。
- **自动压缩阈值**：从环境变量 `AGY_CLI_AUTO_COMPACT_OVERRIDE` 读取（如 `400K`、`0.5M`、`80%`），agy 运行脚本时会把自身的环境变量传下来。未设置时按整个上下文窗口计算，第二行不显示剩余 token。

## 安装

1. 把 `statusline.py` 复制到 `~/.gemini/antigravity-cli/usage-line/statusline.py`。
2. 在 `~/.gemini/antigravity-cli/settings.json` 中加入：
   ```json
   "statusLine": {
     "command": "python3 -I ~/.gemini/antigravity-cli/usage-line/statusline.py",
     "stack_with_default": true
   }
   ```
   - `stack_with_default` 为 `true` 时显示在 agy 内置状态栏下方；改为 `false` 则替换内置状态栏
   - `statusLine` 必须写成对象，写成 `true` / `false` 不会运行脚本
3. 重新启动 agy。

## 验证

```sh
python3 -m unittest discover -s tests       # 单测；样例数据是 agy 1.5.27 实际传入的数据（已脱敏）
python3 statusline.py < tests/payload.json  # 用样例数据直接渲染
```
