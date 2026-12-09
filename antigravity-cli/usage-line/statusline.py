"""agy 状态栏：两行显示当前模型组和另一组的 5h / 7d 用量与重置时刻，以及离自动压缩还有多远。

agy 在状态变化时运行本脚本（最多每 300ms 一次），从 stdin 传入会话状态 JSON，把 stdout 显示在输入框下方。
排版与 Claude Code 的 usage-line mod 对齐（见 ../../claude-code-plugins/usage-line/hooks/line.ts）：

  Gemini     5h 48%  7d 12%  ctx 3%   |  Claude  5h 33%  7d 17%
  AI Pro     19:55   12/16   剩388K   |          20:11   12/16

- 第一行是用了多少：左边色块是当前模型所属的额度组，竖线右边是另一组，整组用标签色
- 第二行（灰色，对齐在对应项正下方）：套餐、各额度的重置时刻、离自动压缩还剩多少 token
- 第二行写重置时刻而非倒计时：agy 只在状态变化时刷新状态栏，空闲时倒计时会停在旧值，时刻不会过时
- 70% 变黄，90% 变红；当前组的数值到 90% 再加粗
- 终端变窄时依次去掉：另一组 → 上下文 → 7d → 5h → 套餐

只用 Python 标准库，兼容 macOS 自带的 Python 3.9。只用 ASCII 和中文，宽度才算得准。
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime

# ---------- 样式 ----------

RESET = "\033[0m"
LABEL = "90"  # 标签与次要信息：亮黑，随终端主题在浅色、深色背景上都可读
RULE = "90"
WARN = "33"
DANGER = "31"
WARN_AT = 0.7
DANGER_AT = 0.9


def _rgb(hex_color: str, background: bool = False) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"{48 if background else 38};2;{r};{g};{b}"


@dataclass(frozen=True)
class Group:
    """一个额度组：同组模型共用 5h 与每周额度。"""

    key: str      # 额度桶 ID 的前缀，如 gemini-5h 的 gemini
    name: str     # 显示名
    color: str    # 识别色：当前组色块的底色，也是另一组名字的颜色
    on_color: str  # 色块底色上的字
    models: tuple[str, ...]  # 模型名里出现这些词就归入本组（小写比较）


GROUPS = (
    Group("gemini", "Gemini", "#4285F4", "#FFFFFF", ("gemini", "orchestrator")),
    # 与 Claude Code 的 usage-line 用同一个橙色，字用深色
    Group("3p", "Claude", "#D97757", "#1B1B1B", ("claude", "gpt")),
)
WINDOWS = (("5h", "5h"), ("weekly", "7d"))  # 桶 ID 后缀 → 标签，按此顺序排列

# 间距与 usage-line 一致：项内 1 格，同组各项 2 格，色块与额度 4 格，组与组之间竖线两边各 2 格
BADGE_GAP = "    "
ITEM_GAP = "  "
GROUP_GAP = "  "


@dataclass
class Span:
    text: str
    style: str = ""  # SGR 参数，如 "1;31"

    def render(self) -> str:
        return f"\033[{self.style}m{self.text}{RESET}" if self.style else self.text


@dataclass
class Cell:
    """一列：上格是额度，下格是它的重置时刻；两格按较宽的补齐，两行才对得上。"""

    top: list[Span]
    bottom: list[Span] = field(default_factory=list)
    fill: str = ""  # 上格是色块时，补齐用同一底色、名字居中


# ---------- 数据 ----------

def parse_threshold(raw: str | None, window: int) -> int | None:
    """解析 AGY_CLI_AUTO_COMPACT_OVERRIDE：700000、800K、0.5M、80%。无法解析返回 None（按整个窗口算）。"""
    if not raw:
        return None
    text = raw.strip().upper()
    try:
        if text.endswith("%"):
            return int(window * float(text[:-1]) / 100) if window else None
        scale = {"K": 1_000, "M": 1_000_000}.get(text[-1:], 1)
        number = float(text[:-1] if scale > 1 else text)
    except ValueError:
        return None
    value = int(number * scale)
    return value if value > 0 else None


def current_group(model_id: str) -> Group | None:
    lowered = model_id.lower()
    return next((g for g in GROUPS if any(word in lowered for word in g.models)), None)


def plan_name(tier: str) -> str:
    """「Google AI Pro」写成「AI Pro」，省下第二行的宽度。"""
    return tier.replace("Google ", "", 1).strip()


# ---------- 格式 ----------

def width(spans: list[Span]) -> int:
    """片段占的终端格数：中文和全角字符算两格。"""
    cells = 0
    for span in spans:
        for ch in span.text:
            c = ord(ch)
            wide = (0x1100 <= c <= 0x115F or 0x2E80 <= c <= 0xA4CF or 0xAC00 <= c <= 0xD7A3
                    or 0xF900 <= c <= 0xFAFF or 0xFE30 <= c <= 0xFE4F or 0xFF00 <= c <= 0xFF60
                    or 0xFFE0 <= c <= 0xFFE6)
            cells += 2 if wide else 1
    return cells


def format_tokens(n: float) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"
    if n >= 1000:
        return f"{round(n / 1000)}K"
    return str(max(0, round(n)))


def format_reset(at: datetime, now: datetime) -> str:
    """重置时刻（本地时间）：今天写 19:55，明天写 明19:55，更远写 12/16。"""
    days = (at.date() - now.date()).days
    if days <= 0:
        return at.strftime("%H:%M")
    if days == 1:
        return "明" + at.strftime("%H:%M")
    return f"{at.month}/{at.day}"


def tone(fraction: float, calm: str, bold: bool) -> str:
    if fraction >= DANGER_AT:
        return f"1;{DANGER}" if bold else DANGER
    if fraction >= WARN_AT:
        return WARN
    return calm


# ---------- 排版 ----------

def windows(group: Group, quota: dict, now: datetime, peer: bool, limit: int) -> list[Cell]:
    cells = []
    for suffix, label in WINDOWS[:limit]:
        bucket = quota.get(f"{group.key}-{suffix}")
        if not isinstance(bucket, dict) or bucket.get("disabled"):
            continue
        head = Span(f"{label} ", LABEL)
        reset = _parse_time(bucket.get("reset_time"))
        if reset is not None and reset <= now:
            # 窗口已过重置时刻、还没有新数据：不拿旧数字充数；新窗口要等下次使用才开始计时
            cells.append(Cell([head, Span("-", LABEL)], [Span("未用", LABEL)]))
            continue
        if "remaining_fraction" in bucket:
            used = 1 - float(bucket["remaining_fraction"])
            value = Span(f"{round(used * 100)}%", tone(used, LABEL if peer else "", not peer))
            under = tone(used, LABEL, False)
        else:
            value = Span(f"剩{bucket.get('remaining_amount', '-')}", LABEL if peer else "")
            under = LABEL
        bottom = [Span(format_reset(reset, now), under)] if reset is not None else []
        cells.append(Cell([head, value], bottom))
    return cells


def context(payload: dict) -> Cell:
    """上下文以自动压缩点为 100%；没设阈值时按整个窗口算，下格空着。"""
    head = Span("ctx ", LABEL)
    ctx = payload.get("context_window") or {}
    window = int(ctx.get("context_window_size") or 0)
    if not window:
        return Cell([head, Span("-", LABEL)])
    tokens = window * float(ctx.get("used_percentage") or 0) / 100
    threshold = parse_threshold(os.environ.get("AGY_CLI_AUTO_COMPACT_OVERRIDE"), window)
    if threshold is None:
        fill = tokens / window
        return Cell([head, Span(f"{round(fill * 100)}%", tone(fill, "", True))])
    if tokens >= threshold:
        return Cell([head, Span("即将压缩", f"1;{DANGER}")])
    fraction = tokens / threshold
    return Cell([head, Span(f"{round(fraction * 100)}%", tone(fraction, "", True))],
                [Span(f"剩{format_tokens(threshold - tokens)}", tone(fraction, LABEL, False))])


def badge(group: Group, plan: str, with_plan: bool) -> Cell:
    style = f"1;{_rgb(group.on_color)};{_rgb(group.color, background=True)}"
    return Cell([Span(f" {group.name} ", style)], [Span(plan, LABEL)] if with_plan and plan else [],
                fill=f"{_rgb(group.on_color)};{_rgb(group.color, background=True)}")


def gap(text: str) -> Cell:
    return Cell([Span(text)], [Span(text)])


def join(cells: list[Cell], sep: str) -> list[Cell]:
    out: list[Cell] = []
    for cell in cells:
        if out:
            out.append(gap(sep))
        out.append(cell)
    return out


def flatten(cells: list[Cell]) -> tuple[list[Span], list[Span]]:
    """每列上下补齐到同宽再拼成两行；第二行除竖线外没有内容就整行不要。"""
    top: list[Span] = []
    bottom: list[Span] = []
    has_bottom = False
    for c in cells:
        w = max(width(c.top), width(c.bottom))
        extra = w - width(c.top)
        if c.fill and extra > 0:
            left = extra // 2
            top += [Span(" " * left, c.fill), *c.top, Span(" " * (extra - left), c.fill)]
        else:
            top += [*c.top, Span(" " * extra)]
        bottom += [*c.bottom, Span(" " * (w - width(c.bottom)))]
        has_bottom = has_bottom or any(s.text.strip() not in ("", "|") for s in c.bottom)
    return _trim(top), (_trim(bottom) if has_bottom else [])


def _trim(spans: list[Span]) -> list[Span]:
    out = list(spans)
    while out and not out[-1].text.strip() and not out[-1].style:
        out.pop()
    return out


# 从宽到窄取第一个放得下的：另一组 → 上下文 → 7d → 5h → 套餐
VARIANTS = (
    dict(peer=True, ctx=True, plan=True, windows=2),
    dict(peer=False, ctx=True, plan=True, windows=2),
    dict(peer=False, ctx=False, plan=True, windows=2),
    dict(peer=False, ctx=False, plan=True, windows=1),
    dict(peer=False, ctx=False, plan=True, windows=0),
    dict(peer=False, ctx=False, plan=False, windows=0),
)


def layout(payload: dict, now: datetime, v: dict) -> tuple[list[Span], list[Span]]:
    quota = payload.get("quota") or {}
    mine = current_group((payload.get("model") or {}).get("id", ""))
    plan = plan_name(payload.get("plan_tier") or "")

    items = windows(mine, quota, now, peer=False, limit=v["windows"]) if mine else []
    if v["ctx"]:
        items.append(context(payload))
    head = [badge(mine, plan, v["plan"])] if mine else []
    first = head + ([gap(BADGE_GAP)] if head and items else []) + join(items, ITEM_GAP)

    groups = [first] if first else []
    if v["peer"]:
        for other in GROUPS:
            if other is mine:
                continue
            cells = windows(other, quota, now, peer=True, limit=2)
            if cells:
                groups.append(join([Cell([Span(other.name, _rgb(other.color))]), *cells], ITEM_GAP))

    rule = Cell([Span("|", RULE)], [Span("|", RULE)])
    cells: list[Cell] = []
    for i, g in enumerate(groups):
        if i:
            cells += [gap(GROUP_GAP), rule, gap(GROUP_GAP)]
        cells += g
    return flatten(cells)


def compose(payload: dict, now: datetime) -> list[str]:
    columns = int(payload.get("terminal_width") or 80)
    top: list[Span] = []
    bottom: list[Span] = []
    for v in VARIANTS:
        top, bottom = layout(payload, now, v)
        if width(top) <= columns and width(bottom) <= columns:
            break
    return ["".join(s.render() for s in line) for line in (top, bottom) if line]


def _parse_time(value: object) -> datetime | None:
    """ISO 8601（UTC，末尾 Z）→ 本地时间；解析不了返回 None。"""
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone()
    except ValueError:
        return None


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        # 状态栏是唯一的输出位置：把错误显示出来，不静默留白
        print(f"\033[{DANGER}musage-line：状态数据无法解析（{exc.msg}）{RESET}")
        print(f"usage-line: invalid JSON on stdin: {exc}; first 200 chars: {raw[:200]!r}", file=sys.stderr)
        return 0
    print("\n".join(compose(payload, datetime.now().astimezone())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
