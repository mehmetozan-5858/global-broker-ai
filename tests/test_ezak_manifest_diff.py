"""Regression tests for E-ZAK revision detection."""
import importlib.util
from pathlib import Path
import unittest

p = Path(__file__).resolve().parents[1] / "scripts" / "ezak_manifest_diff.py"
spec = importlib.util.spec_from_file_location("ezak_manifest_diff", p)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def manifest(items):
    return {"notice": "702997-2026", "amendment": "746528-2026", "ezak_dbid": 47078, "source_index": "https://zakazky.krajbezkorupce.cz/contract_display_47078.html",
            "records": [{"source_url": u, "sha256": h * 64} for u, h in items]}


class RevisionTests(unittest.TestCase):
    def test_unchanged(self):
        a = manifest([("a", "1")])
        self.assertEqual(mod.compare(a, a)["changed"], [])
        self.assertFalse(mod.compare(a, a)["technical_approval"])

    def test_added_removed_and_changed(self):
        result = mod.compare(manifest([("a", "1"), ("b", "2")]),
                             manifest([("a", "9"), ("c", "3")]))
        self.assertEqual(result["added"], ["c"])
        self.assertEqual(result["removed"], ["b"])
        self.assertEqual(result["changed"], ["a"])

    def test_incomplete_and_duplicate_fail_closed(self):
        for bad in (manifest([]), {"ezak_dbid": 47078, "source_index": "x", "records": []},
                    manifest([("a", "1"), ("a", "2")])):
            with self.assertRaises(ValueError):
                mod.compare(manifest([("a", "1")]), bad)

    def test_invalid_digest_is_rejected_even_if_both_manifests_match(self):
        malformed = manifest([("a", "bad")])
        with self.assertRaisesRegex(ValueError, "Invalid SHA-256"):
            mod.compare(malformed, malformed)

    def test_changed_amendment_requires_review_even_when_files_match(self):
        previous = {**manifest([("a", "1")]), "amendment": "746528-2026"}
        current = {**previous, "amendment": "900001-2026"}
        with self.assertRaisesRegex(ValueError, "amendment changed"):
            mod.compare(previous, current)

    def test_missing_or_invalid_revision_identity_rejected(self):
        for field in ("notice", "amendment"):
            for value in (None, "", "unknown"):
                invalid = {**manifest([("a", "1")]), field: value}
                with self.assertRaisesRegex(ValueError, f"invalid TED {field} identity"):
                    mod.compare(invalid, invalid)

    def test_source_identity_change_rejected(self):
        other = manifest([("a", "1")])
        other["ezak_dbid"] = 99
        with self.assertRaises(ValueError):
            mod.compare(manifest([("a", "1")]), other)


if __name__ == "__main__":
    unittest.main()
