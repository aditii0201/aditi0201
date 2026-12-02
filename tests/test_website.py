"""Static portfolio regression checks; standard library only."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import unittest
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1] / "docs"
PREFIX = "/aditi0201/"
class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids = set()
        self.duplicates = []
        self.refs = []
        self.headings = 0
        self.feed(text)
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            if attrs["id"] in self.ids: self.duplicates.append(attrs["id"])
            self.ids.add(attrs["id"])
        if tag == "h1": self.headings += 1
        for key in ("href", "src"):
            if key in attrs: self.refs.append(attrs[key])

class SiteTests(unittest.TestCase):
    def test_pages_and_assets(self):
        paths = sorted(ROOT.glob("*.html"))
        self.assertEqual(len(paths), 8)
        for path in paths:
            raw = path.read_text(encoding="utf-8")
            page = Page(raw)
            self.assertEqual(page.headings, 1, path)
            self.assertFalse(page.duplicates, (path, page.duplicates))
            self.assertIn('lang="en"', raw)
            for ref in page.refs:
                url = urlsplit(ref)
                if url.scheme or url.netloc: continue
                dest = unquote(url.path)
                if dest.startswith(PREFIX): target = ROOT / dest[len(PREFIX):]
                elif dest.startswith("/"): self.fail(f"Unexpected root URL {ref}")
                else: target = path.parent / dest if dest else path
                if target.is_dir(): target = target / "index.html"
                self.assertTrue(target.is_file(), (path.name, ref))
                if url.fragment and target.suffix == ".html":
                    self.assertIn(url.fragment, Page(target.read_text(encoding="utf-8")).ids, (path.name, ref))
    def test_privacy(self):
        for p in ROOT.rglob("*"):
            if p.suffix in (".html", ".js", ".css", ".md", ".txt", ".xml"):
                raw = p.read_text(encoding="utf-8")
                self.assertNotRegex(raw, r"(?i)[A-Z0-9._%+-]+@(?:gmail\.com|ethara\.ai)")
                self.assertNotRegex(raw, r"\+91\s*\d{10}")
    def test_pdf(self):
        data = (ROOT / "assets/Aditi_Singh_Baghel_Public_Resume.pdf").read_bytes()
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertTrue(data.rstrip().endswith(b"%%EOF"))
    def test_sitemap(self):
        tree = ET.parse(ROOT / "sitemap.xml")
        links = tree.findall("{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
        self.assertEqual(len(links), 7)
        for link in links:
            self.assertTrue((ROOT / (urlsplit(link.text).path[len(PREFIX):] or "index.html")).is_file())
        self.assertIn("sitemap.xml", (ROOT / "robots.txt").read_text())
if __name__ == "__main__":
    unittest.main(verbosity=2)
