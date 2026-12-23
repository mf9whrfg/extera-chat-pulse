"""Comprehensive unit tests for Chat Pulse (exteraGram plugin)."""

from __future__ import annotations

import ast
import datetime as dt
import importlib.machinery
import importlib.util
import json
import os
import re
import tempfile
import threading
import unittest

PLUGIN_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "chat_pulse.plugin")
)


def _load_plugin_module():
    loader = importlib.machinery.SourceFileLoader("chat_pulse", PLUGIN_PATH)
    spec = importlib.util.spec_from_loader("chat_pulse", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


cp = _load_plugin_module()


class TestPluginMetadata(unittest.TestCase):
    def setUp(self):
        with open(PLUGIN_PATH, "r", encoding="utf-8") as fh:
            self.source = fh.read()
        self.tree = ast.parse(self.source, filename=PLUGIN_PATH)

    def test_valid_ast_and_metadata_literals(self):
        allowed_keys = {
            "__id__",
            "__name__",
            "__description__",
            "__author__",
            "__version__",
            "__icon__",
            "__min_version__",
            "__requirements__",
            "__app_version__",
            "__sdk_version__",
            "__category__",
        }
        found = {}
        for node in self.tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                target = node.targets[0]
                if isinstance(target, ast.Name) and target.id in allowed_keys:
                    found[target.id] = ast.literal_eval(node.value)

        self.assertIn("__id__", found)
        self.assertIn("__name__", found)
        self.assertRegex(found["__id__"], r"^[a-zA-Z][a-zA-Z0-9_-]{1,31}$")
        self.assertIsInstance(found["__name__"], str)
        self.assertGreater(len(found["__name__"]), 0)
        self.assertIsInstance(found["__requirements__"], list)
        self.assertEqual(found["__requirements__"], [])
        self.assertIsInstance(found["__category__"], list)
        self.assertLessEqual(len(found["__category__"]), 3)
        valid_cats = {
            "appearance", "chats", "media", "privacy",
            "tools", "integrations", "fun", "libraries",
        }
        for c in found["__category__"]:
            self.assertIn(c, valid_cats)

    def test_single_plugin_class_inheriting_base_plugin(self):
        plugin_classes = []
        for node in self.tree.body:
            if isinstance(node, ast.ClassDef):
                for base in node.bases:
                    if isinstance(base, ast.Name) and base.id == "BasePlugin":
                        plugin_classes.append(node.name)
        self.assertEqual(plugin_classes, ["ChatPulsePlugin"])


class TestFormattingAndColorHelpers(unittest.TestCase):
    def test_plural_day_unit_ru(self):
        self.assertEqual(cp.plural_day_unit(0, "ru"), "дней")
        self.assertEqual(cp.plural_day_unit(1, "ru"), "день")
        self.assertEqual(cp.plural_day_unit(2, "ru"), "дня")
        self.assertEqual(cp.plural_day_unit(4, "ru"), "дня")
        self.assertEqual(cp.plural_day_unit(5, "ru"), "дней")
        self.assertEqual(cp.plural_day_unit(11, "ru"), "дней")
        self.assertEqual(cp.plural_day_unit(12, "ru"), "дней")
        self.assertEqual(cp.plural_day_unit(14, "ru"), "дней")
        self.assertEqual(cp.plural_day_unit(21, "ru"), "день")
        self.assertEqual(cp.plural_day_unit(22, "ru"), "дня")
        self.assertEqual(cp.plural_day_unit(101, "ru"), "день")

    def test_plural_day_unit_en(self):
        self.assertEqual(cp.plural_day_unit(0, "en"), "days")
        self.assertEqual(cp.plural_day_unit(1, "en"), "day")
        self.assertEqual(cp.plural_day_unit(2, "en"), "days")

    def test_format_duration(self):
        self.assertEqual(cp.format_duration(None, "ru"), "—")
        self.assertEqual(cp.format_duration(-5, "en"), "—")
        self.assertEqual(cp.format_duration(12, "ru"), "<1м")
        self.assertEqual(cp.format_duration(12, "en"), "<1m")
        self.assertEqual(cp.format_duration(240, "ru"), "4м")
        self.assertEqual(cp.format_duration(3600, "en"), "1h")
        self.assertEqual(cp.format_duration(3600 + 720, "ru"), "1ч 12м")
        self.assertEqual(cp.format_duration(86400 * 2, "en"), "2d")
        self.assertEqual(cp.format_duration(86400 * 2 + 3600 * 3, "ru"), "2д 3ч")

    def test_signed_32bit_argb(self):
        white = cp.rgb_to_signed_argb(0xFFFFFF, 255)
        self.assertEqual(white, -1)
        self.assertTrue(-(2**31) <= white < 2**31)
        semi = cp.argb_with_alpha(0xFF8A00, 128)
        self.assertTrue(-(2**31) <= semi < 2**31)
        self.assertEqual((semi >> 24) & 0xFF, 128)
        self.assertEqual(semi & 0xFFFFFF, 0xFF8A00)

    def test_is_color_dark(self):
        self.assertTrue(cp.is_color_dark(cp.rgb_to_signed_argb(0x0E1621)))
        self.assertFalse(cp.is_color_dark(cp.rgb_to_signed_argb(0xFFFFFF)))

    def test_streak_tiers(self):
        self.assertEqual(cp.streak_tier(0)[2], "idle")
        self.assertEqual(cp.streak_tier(1)[2], "spark")
        self.assertEqual(cp.streak_tier(3)[2], "warm")
        self.assertEqual(cp.streak_tier(10)[2], "hot")
        self.assertEqual(cp.streak_tier(45)[2], "inferno")
        self.assertEqual(cp.streak_tier(120)[2], "legend")

    def test_parse_offset_dp(self):
        self.assertEqual(cp.parse_offset_dp("12"), 12)
        self.assertEqual(cp.parse_offset_dp("abc", default=6), 6)
        self.assertEqual(cp.parse_offset_dp("999", max_v=160), 160)
        self.assertEqual(cp.parse_offset_dp("-50", min_v=-20), -20)


class TestStreaksAndSeries(unittest.TestCase):
    def test_empty(self):
        res = cp.compute_streaks({}, today=dt.date(2026, 12, 23))
        self.assertEqual(res["current"], 0)
        self.assertEqual(res["best"], 0)
        self.assertFalse(res["active_today"])
        self.assertFalse(res["at_risk"])

    def test_active_today_with_longer_historical_best(self):
        days = {
            "2026-12-01": [1, 1],
            "2026-12-02": [2, 0],
            "2026-12-03": [0, 3],
            "2026-12-04": [1, 2],
            "2026-12-05": [1, 1],
            # gap
            "2026-12-21": [1, 0],
            "2026-12-22": [0, 1],
            "2026-12-23": [2, 1],
        }
        res = cp.compute_streaks(days, today=dt.date(2026, 12, 23))
        self.assertEqual(res["current"], 3)
        self.assertEqual(res["best"], 5)
        self.assertTrue(res["active_today"])
        self.assertFalse(res["at_risk"])
        self.assertEqual(res["active_days"], 8)

    def test_at_risk_from_yesterday(self):
        days = {
            "2026-12-20": [1, 0],
            "2026-12-21": [2, 1],
            "2026-12-22": [0, 3],
        }
        res = cp.compute_streaks(days, today=dt.date(2026, 12, 23))
        self.assertEqual(res["current"], 3)
        self.assertFalse(res["active_today"])
        self.assertTrue(res["at_risk"])

    def test_mutual_mode(self):
        days = {
            "2026-12-21": [2, 1],
            "2026-12-22": [3, 0],  # one-sided
            "2026-12-23": [1, 2],
        }
        res = cp.compute_streaks(days, today=dt.date(2026, 12, 23), mode=cp.STREAK_MUTUAL)
        self.assertEqual(res["current"], 1)
        self.assertEqual(res["best"], 1)
        self.assertEqual(res["active_days"], 2)

    def test_build_daily_series(self):
        days = {"2026-12-23": [4, 6], "2026-12-17": [1, 2]}
        series = cp.build_daily_series(
            days, num_days=7, today=dt.date(2026, 12, 23), weekdays_str=cp.STRINGS["ru"]["weekdays"]
        )
        self.assertEqual(len(series), 7)
        self.assertEqual(series[0]["date"], "2026-12-17")
        self.assertEqual(series[0]["total"], 3)
        self.assertEqual(series[-1]["date"], "2026-12-23")
        self.assertEqual(series[-1]["in"], 4)
        self.assertEqual(series[-1]["out"], 6)
        self.assertTrue(series[-1]["is_today"])
        self.assertFalse(series[0]["is_today"])


class TestAccountStatsStore(unittest.TestCase):
    def _ts(self, y, mo, d, h=12, mi=0, s=0):
        return int(dt.datetime(y, mo, d, h, mi, s, tzinfo=dt.timezone.utc).timestamp())

    def test_ingest_dedup_and_reply_time(self):
        store = cp.AccountStatsStore(account=0, tz=dt.timezone.utc)
        msgs = [
            (1, self._ts(2026, 12, 22, 10, 0), False),   # them
            (2, self._ts(2026, 12, 22, 10, 5), True),    # me replies in 300s
            (3, self._ts(2026, 12, 22, 10, 15), False),  # them reply in 600s
            (4, self._ts(2026, 12, 22, 23, 50), True),   # > 12h gap ignored below
            (5, self._ts(2026, 12, 23, 18, 0), False),   # 18h10m later -> ignored by 12h cutoff
        ]
        added = store.ingest_messages(101, msgs, max_gap_seconds=12 * 3600, title="Alice", kind="private")
        self.assertEqual(added, 5)
        # Re-ingesting exact same IDs adds 0
        added_again = store.ingest_messages(101, msgs, max_gap_seconds=12 * 3600)
        self.assertEqual(added_again, 0)

        snap = store.get_snapshot(101, lang="ru", today=dt.date(2026, 12, 23))
        self.assertEqual(snap["streak"], 2)
        self.assertEqual(snap["total_in"], 3)
        self.assertEqual(snap["total_out"], 2)
        self.assertEqual(snap["avg_reply_me"], 300.0)
        self.assertEqual(snap["avg_reply_them"], 600.0)
        self.assertEqual(snap["avg_reply_combined"], 450.0)
        self.assertEqual(snap["peak_hour"], 10)
        self.assertEqual(snap["today_count"], 1)

    def test_persistence_roundtrip_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "stats_acc_0.json")
            s1 = cp.AccountStatsStore(account=0, file_path=path, tz=dt.timezone.utc)
            s1.ingest_messages(
                42,
                [(10, self._ts(2026, 12, 23, 14, 0), True)],
                title="Bob",
                kind="private",
                mark_scanned=True,
            )
            self.assertTrue(s1.save())
            self.assertFalse(s1.save())  # no dirty changes left

            s2 = cp.AccountStatsStore(account=0, file_path=path, tz=dt.timezone.utc)
            s2.load()
            self.assertFalse(s2.needs_auto_scan(42))
            self.assertTrue(s2.needs_auto_scan(999))
            snap = s2.get_snapshot(42, today=dt.date(2026, 12, 23))
            self.assertEqual(snap["total"], 1)
            self.assertEqual(snap["title"], "Bob")

            # Reset single dialog
            self.assertTrue(s2.reset_dialog(42))
            self.assertFalse(s2.reset_dialog(42))
            self.assertEqual(s2.get_snapshot(42, today=dt.date(2026, 12, 23))["total"], 0)

    def test_seen_ids_are_bounded(self):
        store = cp.AccountStatsStore(account=0, tz=dt.timezone.utc)
        base_ts = self._ts(2026, 12, 20, 12, 0)
        msgs = [(i, base_ts + i * 10, bool(i % 2)) for i in range(1, cp.MAX_SEEN_IDS + 120)]
        store.ingest_messages(7, msgs)
        self.assertLessEqual(len(store.dialogs["7"]["seen_ids"]), cp.MAX_SEEN_IDS)

    def test_leaderboard_sorting(self):
        store = cp.AccountStatsStore(account=0, tz=dt.timezone.utc)
        today = dt.date(2026, 12, 23)
        store.ingest_messages(
            1,
            [
                (1, self._ts(2026, 12, 23, 9, 0), True),
            ],
            title="Short",
        )
        store.ingest_messages(
            2,
            [
                (1, self._ts(2026, 12, 21, 9, 0), True),
                (2, self._ts(2026, 12, 22, 9, 0), False),
                (3, self._ts(2026, 12, 23, 9, 0), True),
            ],
            title="Longer",
        )
        board = store.get_leaderboard(today=today)
        self.assertEqual([x["title"] for x in board], ["Longer", "Short"])

    def test_concurrent_ingestion(self):
        store = cp.AccountStatsStore(account=0, tz=dt.timezone.utc)
        base_ts = self._ts(2026, 12, 23, 12, 0)
        errors = []

        def worker(offset: int):
            try:
                batch = [(offset + i, base_ts + i, bool(i % 2)) for i in range(1, 51)]
                store.ingest_messages(555, batch)
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(t * 100,)) for t in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(errors, [])
        snap = store.get_snapshot(555, today=dt.date(2026, 12, 23))
        self.assertEqual(snap["total"], 250)


class TestDiagnosticsAndPillHelpers(unittest.TestCase):
    def test_log_buffer_ring_and_dump(self):
        buf = cp.LogBuffer(max_entries=10)
        for i in range(15):
            buf.add("info", f"event {i}")
        self.assertEqual(buf.count(), 10)
        dumped = buf.dump(header="HEAD")
        self.assertTrue(dumped.startswith("HEAD\n"))
        self.assertNotIn("event 4", dumped)
        self.assertIn("event 14", dumped)
        buf.clear()
        self.assertEqual(buf.count(), 0)
        self.assertEqual(buf.dump(header="HEAD"), "HEAD")

    def test_resolve_accent_hex(self):
        self.assertEqual(cp.resolve_accent_hex(0xFF8A00, 0), 0xFF8A00)  # auto
        self.assertEqual(cp.resolve_accent_hex(0xFF8A00, 1), 0x2AABEE)  # Telegram Blue
        self.assertEqual(cp.resolve_accent_hex(0xFF8A00, 999), cp.ACCENT_PRESETS[-1][2])

    def test_compute_pill_alpha(self):
        self.assertEqual(cp.compute_pill_alpha(0), 255)
        self.assertGreater(cp.compute_pill_alpha(1), 200)
        self.assertLess(cp.compute_pill_alpha(4), 170)

    def test_resolve_pill_elements(self):
        self.assertEqual(cp.resolve_pill_elements(cp.STYLE_FULL, True, True), (True, True))
        self.assertEqual(cp.resolve_pill_elements(cp.STYLE_FULL, False, True), (False, True))
        self.assertEqual(cp.resolve_pill_elements(cp.STYLE_BARS, True, True), (True, False))
        self.assertEqual(cp.resolve_pill_elements(cp.STYLE_COMPACT, True, True), (False, True))
        self.assertEqual(cp.resolve_pill_elements(cp.STYLE_STREAK_ONLY, True, True), (False, False))


if __name__ == "__main__":
    unittest.main()
