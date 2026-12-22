import tempfile
import unittest
from catalog import Catalog, LIMIT, read_pages


class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Catalog(tmp.name)
        self.add = lambda name, data: self.db.add(name, data, str.splitlines)

    def test_duplicate_content(self):
        doc, _ = self.add("A.md", b"Loaner laptops")
        self.assertEqual(self.add("B.txt", b"Loaner laptops"), (doc, False))
        self.assertEqual(len(self.db.documents()), 1)

    def test_conflict(self):
        self.add("A.txt", b"original")
        with self.assertRaises(ValueError):
            self.add("A.txt", b"changed")
        self.assertEqual(self.db.passages()[0]["body"], "original")

    def test_delete_and_search(self):
        doc, _ = self.add("A.txt", b"travel\nreceipts")
        self.assertEqual(doc["chunks"], 2)
        self.assertEqual(self.db.keyword("receipts?")[0]["name"], "A.txt")
        self.db.remove(doc["id"])
        self.assertFalse(self.db.keyword("travel"))
        self.assertFalse(self.db.documents())

    def test_bad_uploads(self):
        for name, data in [("a.txt", b" "), ("a.exe", b"bin"), ("b.md", b"\xff"),
                           ("a.md", b"x" * (LIMIT + 1))]:
            with self.assertRaises(ValueError):
                read_pages(name, data)

    def test_empty_keyword(self):
        self.assertEqual(self.db.keyword("???"), [])
