"""statusline.py 的测试：只用标准库，`python3 -m unittest discover -s tests` 运行。

样例数据 payload.json 是 agy 1.5.27 实际传给状态栏脚本的数据（已去掉邮箱与本机路径）。
"""

import copy
import json
import os
import re
import subprocess
import sys
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "statusline.py"
sys.path.insert(0, str(SCRIPT.parent))
import statusline as sl  # noqa: E402

PAYLOAD = json.loads((HERE / "payload.json").read_text(encoding="utf-8"))
ANSI = re.compile(r"\x1b\[[0-9;]*m")
# 样例里 gemini-5h 在 19:55Z 重置；以当天 16:00Z 为「现在」
NOW = datetime(2026, 12, 9, 16, 0, tzinfo=timezone.utc)


def plain(lines):
    return [ANSI.sub("", line) for line in lines]


class TimezoneCase(unittest.TestCase):
    """重置时刻按本地时间显示；测试固定在 UTC，结果才与运行机器无关。"""

    def setUp(self):
        self._tz = os.environ.get("TZ")
        os.environ["TZ"] = "UTC"
        time.tzset()
        self._env = os.environ.get("AGY_CLI_AUTO_COMPACT_OVERRIDE")
        os.environ["AGY_CLI_AUTO_COMPACT_OVERRIDE"] = "400K"

    def tearDown(self):
        for key, value in (("TZ", self._tz), ("AGY_CLI_AUTO_COMPACT_OVERRIDE", self._env)):
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        time.tzset()

    def payload(self, **changes):
        data = copy.deepcopy(PAYLOAD)
        data.update(changes)
        return data


class LayoutTest(TimezoneCase):
    def test_full_width_two_aligned_rows(self):
        data = self.payload()
        data["context_window"]["used_percentage"] = 1.2
        self.assertEqual(plain(sl.compose(data, NOW)), [
            " Gemini     5h 48%  7d 12%  ctx 3%  |  Claude  5h 33%  7d 17%",
            "AI Pro      19:55   12/16   剩387K  |          20:11   12/16",
        ])

    def test_current_group_follows_the_model(self):
        data = self.payload(model={"id": "Claude Opus 5.5 (Thinking)"})
        top = plain(sl.compose(data, NOW))[0]
        self.assertTrue(top.startswith(" Claude     5h 33%  7d 17%"))
        self.assertIn("|  Gemini  5h 48%  7d 12%", top)

    def test_narrow_terminal_drops_the_other_group_first(self):
        top, bottom = plain(sl.compose(self.payload(terminal_width=50), NOW))
        self.assertEqual(top, " Gemini     5h 48%  7d 12%  ctx 0%")
        self.assertEqual(bottom, "AI Pro      19:55   12/16   剩400K")

    def test_badge_and_plan_are_dropped_last(self):
        self.assertEqual(plain(sl.compose(self.payload(terminal_width=10), NOW)), [" Gemini ", "AI Pro"])

    def test_expired_window_shows_unused_instead_of_stale_numbers(self):
        later = datetime(2026, 12, 9, 21, 0, tzinfo=timezone.utc)
        top, bottom = plain(sl.compose(self.payload(), later))
        self.assertIn("5h -", top)
        self.assertIn("未用", bottom)


class ToneTest(TimezoneCase):
    def test_warn_and_danger_colors(self):
        data = self.payload()
        data["quota"]["gemini-5h"]["remaining_fraction"] = 0.25  # 用了 75%
        data["quota"]["gemini-weekly"]["remaining_fraction"] = 0.05  # 用了 95%
        data["quota"]["3p-5h"]["remaining_fraction"] = 0.05
        top = sl.compose(data, NOW)[0]
        self.assertIn("\x1b[33m75%", top)          # 当前组 70% 变黄
        self.assertIn("\x1b[1;31m95%", top)        # 当前组 90% 红色加粗
        self.assertIn("\x1b[31m95%", top.split("|")[1])  # 另一组 90% 只变红不加粗


class ContextTest(TimezoneCase):
    def ctx(self, used_percentage, threshold):
        data = self.payload(terminal_width=50)
        data["context_window"]["used_percentage"] = used_percentage
        if threshold is None:
            os.environ.pop("AGY_CLI_AUTO_COMPACT_OVERRIDE")
        else:
            os.environ["AGY_CLI_AUTO_COMPACT_OVERRIDE"] = threshold
        return plain(sl.compose(data, NOW))

    def test_progress_is_measured_against_the_compaction_point(self):
        top, bottom = self.ctx(19.07, "400K")  # 约 200K / 400K
        self.assertTrue(top.endswith("ctx 50%"))
        self.assertTrue(bottom.endswith("剩200K"))

    def test_without_threshold_uses_whole_window(self):
        top, bottom = self.ctx(25, None)
        self.assertTrue(top.endswith("ctx 25%"))
        self.assertFalse(bottom.endswith("K"))

    def test_past_threshold(self):
        self.assertTrue(self.ctx(50, "400K")[0].endswith("ctx 即将压缩"))

    def test_threshold_formats(self):
        window = 1_000_000
        self.assertEqual(sl.parse_threshold("400K", window), 400_000)
        self.assertEqual(sl.parse_threshold("0.5M", window), 500_000)
        self.assertEqual(sl.parse_threshold("80%", window), 800_000)
        self.assertEqual(sl.parse_threshold("700000", window), 700_000)
        for bad in ("", "abc", "0", "-5K", None):
            self.assertIsNone(sl.parse_threshold(bad, window), bad)


class FormatTest(unittest.TestCase):
    def test_reset_time(self):
        now = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
        self.assertEqual(sl.format_reset(datetime(2026, 12, 9, 19, 55, tzinfo=timezone.utc), now), "19:55")
        self.assertEqual(sl.format_reset(datetime(2026, 12, 10, 2, 5, tzinfo=timezone.utc), now), "明02:05")
        self.assertEqual(sl.format_reset(datetime(2026, 12, 16, 14, 55, tzinfo=timezone.utc), now), "12/16")

    def test_group_of_model(self):
        self.assertEqual(sl.current_group("Gemini 4 Carbon (Medium)").key, "gemini")
        self.assertEqual(sl.current_group("Orchestrator (Argon)").key, "gemini")
        self.assertEqual(sl.current_group("Claude Sonnet 5.5").key, "3p")
        self.assertIsNone(sl.current_group("Some Future Model"))

    def test_width_counts_chinese_as_two(self):
        self.assertEqual(sl.width([sl.Span("剩400K")]), 6)


class ScriptTest(unittest.TestCase):
    def run_script(self, stdin, python=sys.executable):
        return subprocess.run([python, "-I", str(SCRIPT)], input=stdin, capture_output=True, text=True, timeout=30)

    def test_invalid_input_is_shown_not_swallowed(self):
        proc = self.run_script("不是 JSON")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("状态数据无法解析", proc.stdout)
        self.assertIn("invalid JSON", proc.stderr)

    @unittest.skipUnless(Path("/usr/bin/python3").exists(), "本机没有系统自带的 python3")
    def test_runs_under_system_python(self):
        # agy 按自己的 PATH 调用 python3，可能落到 macOS 自带的 3.9
        proc = self.run_script(json.dumps(PAYLOAD), python="/usr/bin/python3")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Gemini", proc.stdout)


if __name__ == "__main__":
    unittest.main()
