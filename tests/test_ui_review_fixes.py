"""Regressions from the full UI review: flat segments, MOMENT fallback, message language."""
from __future__ import annotations

import io
import unittest
from unittest.mock import patch

import numpy as np

from app import create_app
from backend import helpers, llm_service, moment_imputer, segment_search
from backend.messages_en import localize_payload, to_english


def _segment(name, values):
    return {"key": name, "label": name, "values": list(values), "timestamps": []}


class FlatSegmentTest(unittest.TestCase):
    def setUp(self):
        self.query = helpers.z_normalize(np.array([0.0, 1, 4, 9, 4, 1, 0, 0]))
        self.wave = _segment("wave", [5, 1, 2, 2, 7, 3, 3, 1])
        self.flat = _segment("flat", [3] * 8)

    def _keys(self, query, **kw):
        kw.setdefault("normalize", True)
        rows = segment_search.match_segments([self.flat, self.wave], query, method="euclidean", top_k=5,
                                             threshold=0, **kw)
        return [r["key"] for r in rows]

    def test_flat_segment_is_left_out_for_a_shaped_query(self):
        self.assertEqual(self._keys(self.query), ["wave"])

    def test_flat_query_still_finds_flat_segments(self):
        self.assertEqual(self._keys(np.zeros(8))[0], "flat")

    def test_raw_comparison_keeps_flat_segments(self):
        self.assertIn("flat", self._keys(np.array([3.0] * 8), normalize=False))


class MomentFallbackTest(unittest.TestCase):
    def setUp(self):
        self.values = np.arange(60, dtype=float)
        self.values[20:40] = np.nan

    def test_adaptive_uses_linear_when_moment_is_not_installed(self):
        with patch.object(moment_imputer, "moment_impute", side_effect=ModuleNotFoundError("No module named 'momentfm'")):
            filled = helpers.interpolate_nan(self.values, method="adaptive")
        self.assertFalse(np.isnan(filled[20:40]).any())
        self.assertAlmostEqual(filled[30], 30.0)

    def test_explicit_moment_gives_a_readable_error(self):
        with patch.object(moment_imputer, "moment_impute", side_effect=ModuleNotFoundError("No module named 'momentfm'")):
            with self.assertRaisesRegex(ValueError, "MOMENT"):
                helpers.interpolate_nan(self.values, method="moment")


class MessageLanguageTest(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def _upload(self, lang):
        self.client.set_cookie("lang", lang)
        return self.client.post("/api/upload", data={"file": (io.BytesIO(b""), "empty.csv")},
                                content_type="multipart/form-data")

    def test_error_follows_the_screen_language(self):
        self.assertEqual(self._upload("en").get_json()["error"], "[empty.csv] The file is empty.")
        self.assertEqual(self._upload("ko").get_json()["error"], "[empty.csv] 빈 파일입니다.")

    def test_status_code_is_kept(self):
        self.assertEqual(self._upload("en").status_code, 400)

    def test_values_are_carried_over(self):
        self.assertEqual(to_english("행이 5개보다 적습니다 (읽은 행: 2)"), "Fewer than 5 rows (rows read: 2)")
        self.assertEqual(to_english("열 구성이 다른 파일이 있습니다: a.csv 외 2개. 나머지 3개는 [x, y] 입니다."),
                         "Some files have different columns: a.csv and 2 more. The other 3 have [x, y].")

    def test_unknown_message_is_left_alone(self):
        self.assertEqual(to_english("처음 보는 오류"), "처음 보는 오류")

    def test_only_error_and_warnings_change(self):
        self.assertEqual(localize_payload({"error": "빈 파일입니다.", "name": "빈 파일입니다.", "report": {"warnings": ["빈 파일입니다."]}}),
                         {"error": "The file is empty.", "name": "빈 파일입니다.", "report": {"warnings": ["The file is empty."]}})

    def test_model_description_follows_the_screen_language(self):
        model = {"description": "한글 설명", "description_en": "English text"}
        app = create_app()
        with app.test_request_context(headers={"Cookie": "lang=en"}):
            self.assertEqual(llm_service._model_description(model), "English text")
        with app.test_request_context(headers={"Cookie": "lang=ko"}):
            self.assertEqual(llm_service._model_description(model), "한글 설명")
        self.assertEqual(llm_service._model_description(model), "한글 설명")


class FolderUploadNameTest(unittest.TestCase):
    def test_browser_folder_path_is_reduced_to_the_file_name(self):
        from backend.routes.upload import _upload_name
        self.assertEqual(_upload_name("plant_a/line_01.csv"), "line_01.csv")
        self.assertEqual(_upload_name("plant_a\\sub\\line_01.csv"), "line_01.csv")
        self.assertEqual(_upload_name("line_01.csv"), "line_01.csv")

    def test_traversal_is_not_hidden(self):
        from backend.routes.upload import _upload_name
        for bad in ("../evil.csv", "a/../../evil.csv", "/etc/passwd", "folder/"):
            self.assertEqual(_upload_name(bad), bad)


if __name__ == "__main__":
    unittest.main()
