"""No downloads. Run from the repository root."""
import sys
from pathlib import Path
from catalog import Catalog

if __name__ == "__main__":
    db = Catalog("data/demo")
    for path in Path("samples").iterdir():
        db.add(path.name, path.read_bytes(), lambda text: [text.strip()])
    query = " ".join(sys.argv[1:]) or "When do I submit travel expenses?"
    print("SQLite keyword demo |", query)
    hits = db.keyword(query)
    for row in hits:
        print("\n" + row["name"], "page", row["page"])
        print(row["body"])
    if not hits:
        print("No matching passages.")
