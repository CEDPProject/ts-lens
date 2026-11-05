"""config/local overrides and the ChatTS text-only fallback."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from backend import app_config, llm_service, startup


class LocalConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.local = Path(tmp.name)
        patcher = patch.object(app_config, "LOCAL_CONFIG_DIR", self.local)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(setattr, app_config, "_text_ts_cache", None)
        self.tracked = app_config._TEXT_TS_CONFIG_PATH.read_bytes()

    def _write_local(self, relative, data):
        path = self.local / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(data), encoding="utf-8")
        return path

    def test_no_local_file_changes_nothing(self):
        path = app_config._TEXT_TS_CONFIG_PATH
        self.assertEqual(app_config._load_yaml(path), app_config._read_yaml(path))

    def test_local_values_merge_over_tracked_file(self):
        self._write_local("model/text_ts.yaml", {"temperatures": {"shape": 0.0}, "active_model": "m", "models": {"new": {"provider": "vllm"}}})
        base = app_config._read_yaml(app_config._TEXT_TS_CONFIG_PATH)
        merged = app_config._load_yaml(app_config._TEXT_TS_CONFIG_PATH)
        self.assertEqual(merged["temperatures"]["shape"], 0.0)
        self.assertEqual(merged["temperatures"]["paraphrase"], base["temperatures"]["paraphrase"])
        self.assertEqual(merged["active_model"], "m")
        self.assertIn("new", merged["models"])
        self.assertLessEqual(set(base["models"]), set(merged["models"]))

    def test_lists_are_replaced_whole(self):
        self.assertEqual(app_config._deep_merge({"a": [1, 2], "b": 1}, {"a": [3]}), {"a": [3], "b": 1})

    def test_null_removes_a_key(self):
        self.assertEqual(app_config._deep_merge({"m": {"a": 1, "b": 2}}, {"m": {"a": None}}), {"m": {"b": 2}})

    def test_saving_keeps_the_tracked_file_when_local_file_exists(self):
        local = self._write_local("model/text_ts.yaml", {"active_model": "m"})
        data = app_config.cfg_text_ts_raw()
        data["active_model"] = "other"
        app_config.save_text_ts_config(data)
        self.assertEqual(app_config._TEXT_TS_CONFIG_PATH.read_bytes(), self.tracked)
        self.assertEqual(yaml.safe_load(local.read_text(encoding="utf-8"))["active_model"], "other")

    def test_saving_without_local_file_writes_the_tracked_file(self):
        with patch.object(app_config, "_write_yaml") as write:
            app_config.save_text_ts_config({"active_model": "x"})
        self.assertEqual(write.call_args.args[0], app_config._TEXT_TS_CONFIG_PATH)

    def test_runtime_settings_use_local_values(self):
        self._write_local("runtime.yaml", {"mode": "external"})
        self.assertEqual(startup.load_settings()["mode"], "external")


class GenerationTemperatureTest(unittest.TestCase):
    def test_defaults_match_previous_behaviour(self):
        self.assertEqual([llm_service._gen_temperature(k) for k in ("shape", "paraphrase", "describe")], [0.3, 0.5, 0.2])


class ChattsTextOnlyTest(unittest.TestCase):
    def test_text_only_call_goes_to_a_text_llm(self):
        with patch.object(llm_service, "_resolve_model", return_value=("chatts", "chatts-14b", {})), \
                patch.object(llm_service, "_text_fallback_for_chatts", return_value=("vllm", "q", {})) as fallback, \
                patch.object(llm_service, "_call_chatts") as chatts, \
                patch.object(llm_service, "_call_vllm", return_value="named") as vllm:
            self.assertEqual(llm_service.call_llm("name these clusters", task="ts_to_text"), "named")
        fallback.assert_called_once()
        chatts.assert_not_called()
        vllm.assert_called_once()

    def test_text_only_call_without_a_text_llm_returns_nothing(self):
        with patch.object(llm_service, "_resolve_model", return_value=("chatts", "chatts-14b", {})), \
                patch.object(llm_service, "_text_fallback_for_chatts", return_value=("builtin", "", {})), \
                patch.object(llm_service, "_call_chatts") as chatts:
            self.assertEqual(llm_service.call_llm("name these clusters", task="ts_to_text"), "")
        chatts.assert_not_called()

    def test_call_with_series_still_reaches_chatts(self):
        with patch.object(llm_service, "_resolve_model", return_value=("chatts", "chatts-14b", {})), \
                patch.object(llm_service, "_call_chatts", return_value="text") as chatts:
            self.assertEqual(llm_service.call_llm("describe", task="ts_to_text", ts_arrays=[[1.0, 2.0]]), "text")
        chatts.assert_called_once()


if __name__ == "__main__":
    unittest.main()
