import json
import tempfile
import unittest
from pathlib import Path

from collector.store import append_jsonl, read_jsonl, write_atomic, write_json_if_changed


class StoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_append_dedupes_by_key(self):
        path = self.dir / "day.jsonl"
        records = [
            {"id": 1, "value": "a"},
            {"id": 2, "value": "b"},
        ]
        added, skipped = append_jsonl(path, records, lambda r: r["id"])
        self.assertEqual((added, skipped), (2, 0))

        added, skipped = append_jsonl(
            path,
            [{"id": 1, "value": "changed"}, {"id": 3, "value": "c"}],
            lambda r: r["id"],
        )
        self.assertEqual((added, skipped), (1, 1))
        self.assertEqual([row["value"] for row in read_jsonl(path)], ["a", "b", "c"])

    def test_torn_final_line_is_ignored(self):
        path = self.dir / "day.jsonl"
        path.write_text('{"id": 1}\n{"id": 2}\n{"id": 3', encoding="utf-8")
        self.assertEqual(read_jsonl(path), [{"id": 1}, {"id": 2}])

    def test_write_atomic_replaces_file(self):
        path = self.dir / "nested" / "file.bin"
        write_atomic(path, b"one")
        write_atomic(path, b"two")
        self.assertEqual(path.read_bytes(), b"two")
        self.assertFalse((self.dir / "nested" / "file.bin.tmp").exists())

    def test_write_json_if_changed_reports_changes(self):
        path = self.dir / "meta.json"
        self.assertTrue(write_json_if_changed(path, {"b": 2, "a": 1}))
        self.assertFalse(write_json_if_changed(path, {"a": 1, "b": 2}))
        self.assertTrue(write_json_if_changed(path, {"a": 1, "b": 3}))
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"a": 1, "b": 3})


if __name__ == "__main__":
    unittest.main()
