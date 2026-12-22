"""SQLite owns the text. The search index can always be rebuilt from it."""
import hashlib
import re
import sqlite3
from contextlib import closing
from io import BytesIO
from pathlib import Path

LIMIT = 5 * 1024 * 1024


def read_pages(name, raw):
    if len(raw) > LIMIT:
        raise ValueError("Maximum file size is 5 MiB.")
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader
        try:
            reader = PdfReader(BytesIO(raw))
            if len(reader.pages) > 150:
                raise ValueError()
            pages = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:
            raise ValueError("Use a readable, unlocked PDF of up to 150 pages.") from exc
    elif ext in {".txt", ".md"}:
        pages = [raw.decode("utf-8-sig")]
    else:
        raise ValueError("Choose PDF, Markdown or UTF-8 text.")
    if not any(p.strip() for p in pages) or any("\x00" in p for p in pages):
        raise ValueError("No readable text. Scans need OCR first.")
    if sum(map(len, pages)) > 500_000:
        raise ValueError("Split this document into smaller files.")
    return pages


class Catalog:
    def __init__(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "catalog.db"
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS docs(
                    id TEXT PRIMARY KEY, name TEXT UNIQUE, chunks INTEGER);
                CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
                    key UNINDEXED, doc UNINDEXED, page UNINDEXED, body);
            """)

    def rows(self, sql, args=()):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [dict(r) for r in db.execute(sql, args)]

    def documents(self):
        return self.rows("SELECT * FROM docs ORDER BY name")

    def add(self, name, raw, split):
        doc = hashlib.sha256(raw).hexdigest()
        old = self.rows("SELECT * FROM docs WHERE id=?", (doc,))
        if old:
            return old[0], False
        parts = [(doc + "-" + str(i), doc, page, body)
                 for i, (page, body) in enumerate(
                     (n, s) for n, text in enumerate(read_pages(name, raw), 1)
                     for s in split(text) if s.strip())]
        if not parts:
            raise ValueError("No passages found.")
        try:
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("INSERT INTO docs VALUES(?,?,?)", (doc, name, len(parts)))
                db.executemany("INSERT INTO passages VALUES(?,?,?,?)", parts)
        except sqlite3.IntegrityError as exc:
            raise ValueError("Rename the file or delete its previous version.") from exc
        return dict(id=doc, name=name, chunks=len(parts)), True

    def remove(self, doc):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM passages WHERE doc=?", (doc,))
            return db.execute("DELETE FROM docs WHERE id=?", (doc,)).rowcount

    def passages(self, doc=None):
        sql = "SELECT key,doc,name,page,body FROM passages JOIN docs ON doc=id"
        if doc:
            return self.rows(sql + " WHERE doc=?", (doc,))
        return self.rows(sql)

    def keyword(self, query, k=3):
        words = re.findall(r"\w+", query.lower())
        terms = ['"' + w + '"' for w in words if w not in
                 "what when where do is the how a i can my to for of are".split()]
        if not terms:
            return []
        return self.rows("""SELECT name,page,body FROM passages JOIN docs ON doc=id
            WHERE passages MATCH ? ORDER BY rank LIMIT ?""", (" OR ".join(terms), k))
