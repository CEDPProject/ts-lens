"""세 번째 점검에서 고친 것: Basket 내보내기, 평평한 구간, temperature, 로컬 설정, API 입력."""
from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import yaml

from app import create_app
from backend import app_config, helpers, llm_providers, llm_service, segment_search
from backend.db import add_basket_items, get_db
from backend.messages_en import to_english


class BasketRoutesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db_path = Path(tmp.name) / "data.db"
        patcher = patch("backend.db.DB_PATH", db_path)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = create_app().test_client()
        self.dataset = "sample"
        items = []
        for i in range(3):
            items.append({
                "dataset_key": self.dataset, "source_key": self.dataset, "col_name": "x",
                "start_ts": f"2020-01-0{i + 1} 00:00:00", "end_ts": f"2020-01-0{i + 1} 01:00:00",
                "point_count": 2, "values": [1, 2],
                "series": [{"col_name": "x", "values": [1, 2], "timestamps": ["t0", "t1"]},
                           {"col_name": "y", "values": [3, 4], "timestamps": ["t0", "t1"]}],
                "columns": ["x", "y"],
            })
        conn = get_db(db_path)
        self.addCleanup(conn.close)
        self.ids = add_basket_items(conn, items)["ids"]
        for id_, label in zip(self.ids, ("A", "B", "")):
            conn.execute("UPDATE basket_items SET status='confirmed', label=? WHERE id=?", (label, id_))
        conn.commit()

    def _rows(self, query):
        response = self.client.get(f"/api/basket/export?status=confirmed&dataset_key={self.dataset}{query}")
        self.assertEqual(response.status_code, 200)
        return list(csv.DictReader(io.StringIO(response.get_data(as_text=True))))

    def test_move_to_draft_clears_the_label(self):
        self.assertEqual(self.client.put(f"/api/basket/{self.ids[0]}", json={"status": "draft", "label": ""}).status_code, 200)
        row = next(r for r in self.client.get("/api/basket").get_json() if r["id"] == self.ids[0])
        self.assertEqual((row["status"], row["label"]), ("draft", ""))

    def test_export_without_label_keeps_every_group(self):
        self.assertEqual({r["label"] for r in self._rows("")}, {"A", "B", ""})

    def test_export_group_has_only_that_label(self):
        self.assertEqual({r["label"] for r in self._rows("&label=A")}, {"A"})

    def test_empty_label_means_the_unlabeled_group(self):
        self.assertEqual({r["label"] for r in self._rows("&label=")}, {""})

    def test_export_keeps_only_the_chosen_columns(self):
        self.assertEqual({r["col_name"] for r in self._rows("&col=y")}, {"y"})
        self.assertEqual({r["col_name"] for r in self._rows("&col=x&col=y")}, {"x", "y"})
        self.assertEqual({r["col_name"] for r in self._rows("")}, {"x", "y"})


class ExampleQueryFlatTest(unittest.TestCase):
    QUERY = [0.0, 1, 4, 9, 4, 1, 0, 0]

    def setUp(self):
        self.client = create_app().test_client()

    def _search(self, query, others, **kw):
        segments = [{"label": "query", "values": list(query)}]
        segments += [{"label": name, "values": list(values)} for name, values in others]
        body = {"segments": segments, "query_index": 0, "method": "euclidean", "normalize": True, "top_k": 10, "threshold": 0}
        body.update(kw)
        from backend.session_store import DATA_STORE
        DATA_STORE["t3-flat"] = {"values": np.zeros(8), "labels": [], "stats": {}}
        self.addCleanup(DATA_STORE.pop, "t3-flat", None)
        response = self.client.post("/api/search_split_segments/t3-flat", json=body)
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return [r["label"] for r in response.get_json()["results"]]

    def test_flat_segment_is_left_out_for_a_shaped_query(self):
        self.assertEqual(self._search(self.QUERY, [("flat0", [0] * 8), ("flat3", [3] * 8), ("wave", [5, 1, 2, 2, 7, 3, 3, 1])]), ["wave"])

    def test_flat_query_still_finds_flat_segments(self):
        self.assertIn("flat3", self._search([3] * 8, [("flat3", [3] * 8), ("wave", [5, 1, 2, 2, 7, 3, 3, 1])]))

    def test_raw_comparison_keeps_flat_segments(self):
        self.assertIn("flat3", self._search(self.QUERY, [("flat3", [3] * 8)], normalize=False))


class FlatOverlayQueryTest(unittest.TestCase):
    def test_flat_primary_with_shaped_overlay_is_a_shaped_query(self):
        flat_query = np.zeros(8)
        shaped = helpers.z_normalize(np.array([0.0, 1, 4, 9, 4, 1, 0, 0]))
        segments = [{"key": "flat", "label": "flat", "values": [3] * 8},
                    {"key": "wave", "label": "wave", "values": [3] * 8}]
        overlays = [[{"key": "flat", "label": "flat", "values": [2] * 8},
                     {"key": "wave", "label": "wave", "values": [5, 1, 2, 2, 7, 3, 3, 1]}]]
        rows = segment_search.match_segments(segments, flat_query, method="euclidean", top_k=5, threshold=0, normalize=True,
                                             overlay_segments=overlays, overlay_query_shapes=[shaped])
        self.assertEqual([r["key"] for r in rows], ["wave"])


class TemperatureTest(unittest.TestCase):
    def test_zero_turns_sampling_off(self):
        self.assertEqual(llm_providers._sampling_kwargs(0), {"do_sample": False})
        self.assertEqual(llm_providers._sampling_kwargs(0.0), {"do_sample": False})
        self.assertEqual(llm_providers._sampling_kwargs(0.2), {"do_sample": True, "temperature": 0.2})

    def test_chatts_describe_passes_the_temperature_on(self):
        with patch.object(llm_providers, "_call_chatts", return_value="text") as call, \
                patch.object(llm_providers, "_build_structured_response", return_value="{}"):
            llm_providers._call_chatts_describe(np.arange(8.0), "", {}, {}, 0.0)
        self.assertEqual(call.call_args.args[3], 0.0)


class LocalConfigSaveTest(unittest.TestCase):
    def test_override_keeps_only_what_differs(self):
        base = {"a": 1, "b": {"c": 2, "d": 3}, "e": 4}
        data = {"a": 1, "b": {"c": 9, "d": 3}, "f": 5}
        self.assertEqual(app_config._override_for(base, data), {"b": {"c": 9}, "f": 5, "e": None})

    def test_merging_the_override_gives_the_saved_values(self):
        base = {"a": 1, "b": {"c": 2, "d": 3}, "e": 4}
        data = {"a": 2, "b": {"d": 3}, "g": [1]}
        self.assertEqual(app_config._deep_merge(base, app_config._override_for(base, data)), data)

    def test_save_keeps_a_null_removal(self):
        with tempfile.TemporaryDirectory() as tmp:
            local_dir = Path(tmp)
            local = local_dir / "model" / "text_ts.yaml"
            local.parent.mkdir()
            first_key = next(iter(app_config._read_yaml(app_config._TEXT_TS_CONFIG_PATH)))
            local.write_text(yaml.safe_dump({first_key: None}), encoding="utf-8")
            tracked = app_config._TEXT_TS_CONFIG_PATH.read_bytes()
            self.addCleanup(setattr, app_config, "_text_ts_cache", None)
            with patch.object(app_config, "LOCAL_CONFIG_DIR", local_dir):
                merged = app_config._load_yaml(app_config._TEXT_TS_CONFIG_PATH)
                merged["active_model"] = "other"
                app_config.save_text_ts_config(merged)
                saved = yaml.safe_load(local.read_text(encoding="utf-8"))
            self.assertIsNone(saved[first_key])
            self.assertEqual(saved["active_model"], "other")
            self.assertLess(len(saved), 5)
            self.assertEqual(app_config._TEXT_TS_CONFIG_PATH.read_bytes(), tracked)


class LocalPresetFolderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.local = self.root / "local"
        self.tracked = self.root / "tracked"
        self.local.mkdir()
        self.tracked.mkdir()
        (self.tracked / "ds.yaml").write_text(yaml.safe_dump({"kept": {"values": [1, 2, 3]}}), encoding="utf-8")
        for name, value in (("_CUSTOM_PRESETS_DIR", self.local), ("_TRACKED_PRESETS_DIR", self.tracked), ("_custom_presets_cache", {})):
            patcher = patch.object(app_config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_empty_local_folder_still_shows_tracked_presets(self):
        self.assertIn("kept", app_config.cfg_custom_presets("ds"))

    def test_saving_goes_to_the_local_folder_and_keeps_tracked_presets(self):
        app_config.save_custom_preset("new", {"values": [3, 2, 1]}, "ds")
        saved = yaml.safe_load((self.local / "ds.yaml").read_text(encoding="utf-8"))
        self.assertEqual(set(saved), {"kept", "new"})
        self.assertEqual(set(yaml.safe_load((self.tracked / "ds.yaml").read_text(encoding="utf-8"))), {"kept"})


class ApiInputTest(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_missing_content_type_is_a_client_error(self):
        for path in ("/api/moment/analyze_pattern", "/api/moment/analyze_clusters", "/api/evaluate_clusters_llm"):
            self.assertEqual(self.client.post(path, data="x").status_code, 400, path)

    def test_subdivide_rejects_wrong_types(self):
        for body in ({"segments": "x"}, {"segments": [1, 2, 3, 4]}, {"segments": [{"values": [1, 2]}] * 4, "k": "3"}, [1]):
            self.assertEqual(self.client.post("/api/segment_search/subdivide", json=body).status_code, 400, body)

    def test_full_view_csv_has_times(self):
        response = self.client.post("/api/export/test", json={"results": [
            dict(start=0, end=12, length=12, similarity=.9, distance=.1, start_time="2020-01-01 00:00", end_time="2020-01-01 12:00")]})
        rows = list(csv.DictReader(io.StringIO(response.get_data(as_text=True).lstrip("﻿"))))
        self.assertEqual((rows[0]["start_time"], rows[0]["end_time"]), ("2020-01-01 00:00", "2020-01-01 12:00"))

    def test_full_view_csv_times_are_optional(self):
        response = self.client.post("/api/export/test", json={"results": [dict(start=0, end=12, length=12, similarity=.9, distance=.1)]})
        self.assertEqual(response.status_code, 200)


class MessageTableTest(unittest.TestCase):
    def test_new_messages_are_translated(self):
        cases = {
            "파일이 너무 큽니다. 한 번에 200MB 까지 올릴 수 있습니다 (config/app.yaml 의 csv.max_upload_mb).": "up to 200 MB",
            "파일마다 구분자가 달랐습니다: 2종": "2 different delimiters",
            "파일마다 인코딩이 달랐습니다: cp949, utf-8": "different encodings: cp949, utf-8",
            "columns는 열 이름 배열이어야 합니다.": "array of column names",
            "이번 달 외부 LLM 추정 비용 $9.50 가 한도 $10 에 닿았습니다 — 모델 연결 탭에서 한도를 올리거나 다음 달까지 기다리세요": "$9.50 has reached the limit $10",
        }
        for korean, english in cases.items():
            translated = to_english(korean)
            self.assertIn(english, translated)
            self.assertNotRegex(translated, "[가-힣]")


class I18nKeysTest(unittest.TestCase):
    def test_new_keys_exist_in_both_languages(self):
        root = Path(__file__).resolve().parents[1] / "web" / "i18n"
        en = json.loads((root / "en.json").read_text(encoding="utf-8"))
        ko = json.loads((root / "ko.json").read_text(encoding="utf-8"))
        for section, key in (("js", "splitting_segments"), ("preprocess", "processing"), ("basket", "export_no_columns"), ("finder", "discovery_sum_note")):
            self.assertIn(key, en[section])
            self.assertIn(key, ko[section])


if __name__ == "__main__":
    unittest.main()
