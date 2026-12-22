# KnowledgeGPT

A local question-answering app for small collections of internal documents. I wanted to see the paragraph behind an answer, especially when a policy contains several dates or limits. The interface puts retrieved passages beside the result and lets you skip generation entirely.

## Run locally

Use 64-bit Python 3.11. On Windows, extract the folder and double-click **run.bat**. Keep the terminal open. The first launch installs dependencies. Opening the library downloads MiniLM and the first question in Answer mode downloads FLAN-T5 Base. Allow several GB of disk space and an internet connection for setup. No paid API key is required.

Manual setup in PowerShell from this folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open [the app](http://127.0.0.1:8000). Select **Add documents** and select all three fictional policies in `samples`. Try these questions first in Search only, then in Answer.

| Question | What to check in the source |
| --- | --- |
| When are travel expenses due? | travel.md says 14 calendar days after returning |
| How much can I spend on training? | learning.txt says INR 18,000 annually |
| What do I need to report a damaged laptop? | support.txt mentions a Hardware ticket and asset tag |

The lighter `python demo.py "travel receipts"` uses only SQLite keyword matching on the samples. It runs separately without installing packages.

## How it works

1. FastAPI accepts text-based PDF, UTF-8 TXT and Markdown. Uploads are limited to 5 MiB, 150 PDF pages and 500,000 extracted characters. Scans need OCR.
2. LangChain splits each page into overlapping chunks targeting 140 MiniLM tokens with 24 tokens of overlap. SQLite stores the filename, file digest, page numbers and text. Identical bytes share one record.
3. Sentence Transformers encodes the chunks with [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). ChromaDB stores embeddings and passage metadata locally.
4. Search embeds the question and ranks passages by cosine similarity. Answer mode drops scores below 0.30 and gives the remaining text to [FLAN-T5 Base](https://huggingface.co/google/flan-t5-base). The threshold is a heuristic. Scores are similarities, not probabilities.

## HTTP API

Try requests in [Swagger UI](http://127.0.0.1:8000/docs).

| Method | Path | Purpose |
| --- | --- | --- |
| POST | /documents | Upload and index one multipart field named file |
| GET | /documents | List file IDs, names and chunk counts |
| DELETE | /documents/{doc} | Remove one file and its vectors by ID |
| POST | /index | Rebuild all vectors from SQLite |
| POST | /search | Retrieve passages, similarity and retrieval time |
| POST | /ask | Generate an answer with supporting search results |

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ask -ContentType application/json -Body '{"question":"How much is the training budget?","k":3}'
```

## Tests and timing

Use the environment's Python for these commands. On Windows run `cmd` in this directory and enter `.venv\Scripts\activate.bat` first.

```text
python -m unittest -v test_catalog
python -m unittest -v test_api
python benchmark.py --offline
python benchmark.py
```

The API test uses the actual models and an isolated database. The offline check uses SQLite only. The last command builds 1,050 synthetic one-passage policies in a fresh data/bench directory and runs 100 seeded queries after one warm-up. Each query includes a reference code. Inspect benchmark-results.json for median, p95, maximum retrieval latency and the fraction with the intended file in the top three. Timing covers the local query embedding and vector lookup, excluding startup, indexing, HTTP and generation. This workload tests exact document identification within similar policies. Test real paraphrases separately before drawing conclusions about answer quality.

## Limits

Run a single server process on localhost with trusted files. The app serializes operations and has no accounts or per-document permissions. Extracted text is stored unencrypted under data/library. SQL and Chroma writes are separate. After an interrupted upload, retry it or rebuild the index. Rebuilding replaces the vector collection and may take time.

The model sees up to 512 input tokens. Later passages can be truncated. Sources show retrieved evidence, not a guarantee that the model used every passage. Verify numbers and deadlines in the text. Keep private documents, databases and model caches out of Git.
