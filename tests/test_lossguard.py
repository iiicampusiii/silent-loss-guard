"""Tests for lossguard: each property must fail on a detector that reports nothing,
then pass once the real detector is in place."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lossguard


class CompareTests(unittest.TestCase):
    def test_dropped_key_is_reported(self):
        findings = lossguard.compare({"a": 1, "b": 2}, {"a": 1})
        self.assertTrue(
            any(f.kind == "key_removed" and f.path == "b" for f in findings),
            f"expected key_removed at 'b', got: {findings}",
        )

    def test_dropped_list_item_is_reported(self):
        findings = lossguard.compare([1, 2, 3], [1, 2])
        self.assertTrue(
            any(f.kind == "list_shortened" for f in findings),
            f"expected list_shortened, got: {findings}",
        )

    def test_type_change_is_reported(self):
        findings = lossguard.compare({"count": 3}, {"count": "3"})
        self.assertTrue(
            any(f.kind == "type_changed" for f in findings),
            f"expected type_changed, got: {findings}",
        )

    def test_replacement_character_is_reported(self):
        findings = lossguard.compare({"text": "cafe"}, {"text": "caf\ufffd"})
        self.assertTrue(
            any(f.kind == "replacement_char" for f in findings),
            f"expected replacement_char, got: {findings}",
        )

    def test_mojibake_is_reported(self):
        findings = lossguard.compare({"text": "café"}, {"text": "cafÃ©"})
        self.assertTrue(
            any(f.kind == "mojibake" for f in findings),
            f"expected mojibake, got: {findings}",
        )

    def test_repair_returns_original(self):
        self.assertEqual(lossguard.repair_mojibake("cafÃ©"), "café")
        self.assertIsNone(lossguard.repair_mojibake("café"))

    def test_clean_payload_has_no_findings(self):
        before = {"name": "José", "city": "Montréal", "n": 3, "tags": ["a", "b"]}
        after = {"name": "José", "city": "Montréal", "n": 3, "tags": ["a", "b"]}
        self.assertEqual(lossguard.compare(before, after), [])

    def test_growing_list_is_not_loss(self):
        findings = lossguard.compare([1, 2], [1, 2, 3])
        self.assertEqual(
            [f for f in findings if f.severity == "loss"],
            [],
            f"growth must not be reported as loss, got: {findings}",
        )

    def test_nested_path_is_reported(self):
        findings = lossguard.compare({"a": {"b": 1, "c": 2}}, {"a": {"b": 1}})
        self.assertTrue(
            any(f.path == "a.c" and f.kind == "key_removed" for f in findings),
            f"expected key_removed at 'a.c', got: {findings}",
        )

    def test_stripped_accent_is_reported_as_loss(self):
        findings = lossguard.compare({"text": "café"}, {"text": "cafe"})
        self.assertTrue(
            any(f.kind == "value_changed" for f in findings),
            f"expected value_changed for accent stripping, got: {findings}",
        )


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def _write(self, name, payload):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as fh:
            if isinstance(payload, str):
                fh.write(payload)
            else:
                json.dump(payload, fh, ensure_ascii=False)
        return path

    def test_cli_exits_1_on_loss(self):
        before = self._write("before.json", {"a": 1, "b": 2})
        after = self._write("after.json", {"a": 1})
        self.assertEqual(lossguard.main(["diff", before, after]), 1)

    def test_cli_exits_0_when_clean(self):
        before = self._write("b2.json", {"a": 1, "b": "José"})
        after = self._write("a2.json", {"a": 1, "b": "José"})
        self.assertEqual(lossguard.main(["diff", before, after]), 0)

    def test_cli_exits_2_on_invalid_json(self):
        before = self._write("bad.json", "{not json")
        after = self._write("good.json", {"a": 1})
        self.assertEqual(lossguard.main(["diff", before, after]), 2)

    def test_cli_missing_file_exits_2(self):
        self.assertEqual(
            lossguard.main(["diff", os.path.join(self.tmp, "nope.json"),
                            os.path.join(self.tmp, "nope2.json")]),
            2,
        )

    def test_scan_flags_mojibake_in_payload(self):
        payload = self._write("payload.json", {"text": "cafÃ©"})
        self.assertEqual(lossguard.main(["scan", payload]), 1)

    def test_scan_missing_file_exits_2(self):
        self.assertEqual(lossguard.main(["scan", os.path.join(self.tmp, "missing.json")]), 2)

    def test_number_to_string_with_leading_zero_is_loss(self):
        findings = lossguard.compare({"id": 123}, {"id": "00123"})
        self.assertTrue(
            any(f.kind == "type_changed" and f.severity == "loss" for f in findings),
            f"expected a loss for leading-zero coercion, got: {findings}",
        )

    def test_plain_number_string_is_only_a_warning(self):
        findings = lossguard.compare({"n": 3}, {"n": "3"})
        self.assertEqual(
            [f for f in findings if f.severity == "loss"],
            [],
            f"plain numeric coercion must not be a loss, got: {findings}",
        )

    def test_prepend_is_not_loss(self):
        findings = lossguard.compare([1, 2], [0, 1, 2])
        self.assertEqual(
            [f for f in findings if f.severity == "loss"],
            [],
            f"prepending an item is growth, not loss, got: {findings}",
        )

    def test_middle_insert_is_not_loss(self):
        findings = lossguard.compare([1, 2, 3], [1, 9, 2, 3])
        self.assertEqual(
            [f for f in findings if f.severity == "loss"],
            [],
            f"inserting in the middle is growth, not loss, got: {findings}",
        )

    def test_real_drop_is_still_loss_after_multiset_change(self):
        findings = lossguard.compare([1, 2, 3], [1, 2])
        self.assertTrue(
            any(f.kind == "list_shortened" and f.severity == "loss" for f in findings),
            f"expected list_shortened loss, got: {findings}",
        )

    def test_mangled_key_is_reported(self):
        findings = lossguard.compare({"café": 1}, {"cafÃ©": 1})
        self.assertTrue(
            any(f.kind == "mojibake" for f in findings),
            f"expected mojibake on the key, got: {findings}",
        )

    def test_bom_prefixed_json_is_readable(self):
        before = os.path.join(self.tmp, "bom_before.json")
        after = os.path.join(self.tmp, "bom_after.json")
        with open(before, "w", encoding="utf-8-sig") as fh:
            json.dump({"a": 1, "b": "José"}, fh, ensure_ascii=False)
        with open(after, "w", encoding="utf-8-sig") as fh:
            json.dump({"a": 1, "b": "José"}, fh, ensure_ascii=False)
        self.assertEqual(lossguard.main(["diff", before, after]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
