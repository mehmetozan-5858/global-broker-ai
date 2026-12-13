"""Offline tests for official-host E-ZAK annex discovery."""
import importlib.util
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

source = Path(__file__).resolve().parents[1] / "scripts" / "ezak_public_annex_sync.py"
spec = importlib.util.spec_from_file_location("ezak_public_annex_sync", source)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class EzakDiscoveryTests(unittest.TestCase):
    def test_official_host_only(self):
        self.assertTrue(mod.official_url(mod.BASE))
        for url in ("http://zakazky.krajbezkorupce.cz/file.pdf",
                    "https://zakazky.krajbezkorupce.cz.evil.test/file.pdf",
                    "https://evil.test/file.pdf",
                    "https://user@zakazky.krajbezkorupce.cz/file.pdf"):
            with self.subTest(url=url):
                self.assertFalse(mod.official_url(url))

    def test_relative_documents_and_duplicates(self):
        html = b'<html><a href="/document_download_123">PDF</a><a href="/document_download_123">again</a><a href="https://evil.test/file.pdf">bad</a><a href="/docs/annex.xlsx">xlsx</a></html>'
        self.assertEqual(mod.discover(html), [
            "https://zakazky.krajbezkorupce.cz/docs/annex.xlsx",
            "https://zakazky.krajbezkorupce.cz/document_download_123",
        ])

    def test_navigation_links_are_not_treated_as_annexes(self):
        html = b'<html><a href="/documentation/help">help</a><a href="/file_manager">files</a><a href="/contract_display_47078.html">notice</a></html>'
        self.assertEqual(mod.discover(html), [])

    def test_official_document_id_links_and_dedup(self):
        actual = "/document_254114/70456a8a24715db566d2cb2f10172d37-priloha-c-5-zd-technicka-specifikace_27_10_2026-docx"
        html = (f'<html><a href="{actual}">new</a>'
                f'<a href="{actual}">duplicate</a>'
                '<a href="https://evil.test/document_254114/fake-docx">evil</a>'
                '<a href="/manual/document_254114/fake-docx">navigation</a>'
                '<a href="/document_abc/fake-docx">invalid ID</a>'
                '<a href="/document_254114/another/path">nested path</a></html>').encode()
        self.assertEqual(mod.discover(html),
                         ["https://zakazky.krajbezkorupce.cz" + actual])

    def test_invalid_port_is_rejected(self):
        self.assertFalse(mod.official_url("https://zakazky.krajbezkorupce.cz:bad/doc.pdf"))

    def test_empty_or_js_only_index_fails_to_discover(self):
        self.assertEqual(mod.discover(b"<html><script>loadDocuments()</script></html>"), [])

    def test_http_failure_is_recorded_without_response_details(self):
        url = "https://zakazky.krajbezkorupce.cz/docs/annex.xlsx"
        index = b'<html><a href="/docs/annex.xlsx">Annex</a></html>'
        failure = HTTPError(url, 503, "upstream response details", None, None)
        with TemporaryDirectory() as output, patch.object(
            mod, "get_bounded", side_effect=[(index, "text/html", mod.BASE), failure]
        ):
            with self.assertRaisesRegex(ValueError, "Incomplete annex acquisition"):
                mod.sync(Path(output))
            manifest = (Path(output) / "manifest.json").read_text()
        self.assertIn('"http_status": 503', manifest)
        self.assertIn('"accepted": false', manifest)
        self.assertNotIn("upstream response details", manifest)

    def test_bounded_download_rejects_truncated_pdf(self):
        response = MagicMock()
        response.url = mod.BASE
        response.status = 200
        response.headers = {"Content-Length": "100"}
        response.read.return_value = b"%PDF-1.7"
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        with patch.object(mod, "build_opener", return_value=opener):
            with self.assertRaises(mod.IncompleteRead):
                mod.get_bounded(mod.BASE, 1000)

    def test_truncated_office_archive_is_not_saved(self):
        url = "https://zakazky.krajbezkorupce.cz/docs/annex.xlsx"
        index = b'<html><a href="/docs/annex.xlsx">Annex</a></html>'
        with TemporaryDirectory() as output, patch.object(
            mod, "get_bounded", side_effect=[(index, "text/html", mod.BASE),
                                            (bytes.fromhex("504b0304"), "application/octet-stream", url)]
        ):
            with self.assertRaisesRegex(ValueError, "Incomplete annex acquisition"):
                mod.sync(Path(output))
            self.assertIn('"error": "BadZipFile"', (Path(output) / "manifest.json").read_text())
            self.assertEqual(list(Path(output).glob("annex-*")), [])

    def test_download_limits_are_explicit(self):
        self.assertLessEqual(mod.MAX_INDEX, 2_000_000)
        self.assertLessEqual(mod.MAX_FILE, 12_000_000)


if __name__ == "__main__":
    unittest.main()
