# Backend RAG Model Working (PDF → Chunks → Chroma → Retrieval → LLM)

This document explains—step by step—how the backend implements its RAG-style workflow for contract PDFs. The flow is implemented across:
- `backend/services/ingest.py` (PDF ingestion + chunking + ChromaDB storage)
- `backend/services/analyser.py` (LLM clause risk extraction + summary)
- `backend/services/query.py` (RAG Q&A using vector retrieval)
- `backend/api/routes.py` (FastAPI endpoints that orchestrate the above)
- `backend/main.py` (FastAPI app boot + directory setup)

---

## 1) System overview (request lifecycle)

### Endpoints
1. **Upload**: `POST /api/upload`
   - Saves uploaded PDF under `UPLOAD_DIR`
   - Calls `ingest_pdf()` to convert PDF → text chunks → vector store

2. **Analyse (risk extraction)**: `GET /api/analyse/{document_id}`
   - Loads all stored chunks for that document
   - Runs an LLM over each chunk to extract risky clauses (not embedding-based retrieval)
   - Builds an executive summary from extracted highlights

3. **Query (RAG Q&A)**: `POST /api/query`
   - Uses the vector store to retrieve the most relevant chunks for the user question
   - Passes retrieved context to an LLM to answer the question grounded in those excerpts

---

## 2) Ingestion pipeline (`backend/services/ingest.py`)

### 2.1 HTTPS verification patching (network layer)
At the top of `ingest.py`, the code disables TLS verification and suppresses related warnings:
- `ssl._create_default_https_context = ssl._create_unverified_context`
- Monkey-patches `requests.sessions.Session.request()` to always set `kwargs["verify"] = False`

It then creates:
- `sync_client = httpx.Client(verify=False)`
- `async_client = httpx.AsyncClient(verify=False)`

These are passed to embedding / LLM clients later.

### 2.2 Environment + key configuration
Key configuration:
- `load_dotenv()` loads `.env`
- `CHROMA_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")`
- Chunking parameters:
  - `CHUNK_SIZE` (default `800`)
  - `CHUNK_OVERLAP` (default `150`)

### 2.3 Embeddings model selection
`_get_embeddings()` returns LangChain `OpenAIEmbeddings` configured to use an alternate base URL (Azure-like gateway):
- `base_url="https://genailab.tcs.in"`
- `model="azure/genailab-maas-text-embedding-3-large"`
- `api_key=os.getenv("OPENAI_API_KEY")`
- `http_client=sync_client`

This embedding model is used to convert each text chunk into a vector.

### 2.4 Vector store construction per document
`_get_vectorstore(collection_name: str)` creates a Chroma vector store:
- `collection_name=document_id`
- `embedding_function=_get_embeddings()`
- `persist_directory=CHROMA_DIR`

**Important design choice:**
- Each ingested PDF gets its own **Chroma collection** named as `document_id`.
- This makes retrieval scoped to a single document.

### 2.5 PDF extraction
`extract_pages(pdf_path)` uses `pdfplumber`:
- Iterates pages `enumerate(pdf.pages, start=1)`
- `page.extract_text()`; if text is non-empty after stripping, it records `(page_number, text)`.

The resulting `pages` list is therefore **page-aligned**.

### 2.6 Text chunking
`ingest_pdf(pdf_path, filename)`:
1. Generates `document_id = uuid.uuid4()`
2. Extracts pages via `extract_pages()`
3. Creates a `RecursiveCharacterTextSplitter`:
   - `chunk_size=CHUNK_SIZE`
   - `chunk_overlap=CHUNK_OVERLAP`
   - `separators=["\n\n", "\n", ". ", " ", ""]`

Then for each page:
- `chunks = splitter.split_text(page_text)`
- For each chunk, it creates a LangChain `Document` with:
  - `page_content=chunk`
  - `metadata={
      "document_id": document_id,
      "filename": filename,
      "page": page_num
    }`

Thus every stored record retains:
- which PDF (`document_id`)
- which page (`page`)
- the chunk text itself (`page_content`)

### 2.7 Persisting into Chroma
After building `docs: List[Document]`, it stores them:
- `vectorstore = _get_vectorstore(collection_name=document_id)`
- `vectorstore.add_documents(docs)`

Because the collection is persisted, chunk vectors survive process restarts.

### 2.8 Sidecar metadata file
To support UI/debug and analysis, it writes a JSON sidecar:
- `meta_path = Path(CHROMA_DIR) / f"{document_id}.json"`
- Content includes:
  - `document_id`
  - `filename`
  - `total_pages`

This metadata is later retrieved by `get_doc_metadata(document_id)`.

### 2.9 Retrieving all chunks (for analysis)
`get_all_chunks(document_id)` is **not vector search**.
It uses Chroma’s persistent client API:
- `client = chromadb.PersistentClient(path=CHROMA_DIR)`
- `collection = client.get_collection(name=document_id)`
- `result = collection.get(include=["documents", "metadatas"])`

Then it reconstructs a list of LangChain `Document` objects:
- `Document(page_content=text, metadata=meta or {})`

So `analyse_document()` later processes *every chunk*, regardless of relevance.

---

## 3) Risk clause extraction (`backend/services/analyser.py`)

This module performs “analysis” by running an LLM on every chunk. It is **not retrieval-Augmented** in the embedding sense; it is closer to “LLM over full document chunks”.

### 3.1 Data flow
`analyse_document(document_id)`:
1. Loads sidecar metadata via `get_doc_metadata(document_id)`
2. Loads **all** stored chunks via `get_all_chunks(document_id)`
3. Runs:
   - `highlights = analyse_chunks(chunks)`
   - `(summary, overall_risk) = build_summary(highlights)`
4. Deduplicates clause highlights by `h.text[:80]`
5. Returns an `AnalysisResult`

### 3.2 Per-chunk clause risk extraction
`analyse_chunks(chunks)`:
- If `chunks` is empty, returns `[]`
- Builds an LLM using `_build_llm()`:
  - `base_url="https://genailab.tcs.in"`
  - `model="gemini-2.5-flash-lite"`
  - `temperature=0`
  - `api_key="sk-PvsFumhI0iuEQeKD3AMwBw"` (hard-coded in this file)
  - `http_client=client` where `client = httpx.Client(verify=False)`

#### Prompting
Two-part prompt:
- `RISK_SYSTEM`: instructions to output **ONLY a JSON array** describing risky clauses found in the given chunk.
- `RISK_HUMAN`: supplies:
  - `page {page}`
  - the chunk text

The chain is:
- `risk_prompt | llm | StrOutputParser()`

#### Invocation loop
For each chunk:
- Skip if `len(chunk.page_content.strip()) < 40`
- Determine `page = chunk.metadata.get("page", 0)`
- Run LLM:
  - `raw = chain.invoke({"page": page, "chunk": chunk.page_content})`
- Parse JSON robustly via `_safe_parse_json(raw)`
  - Removes markdown fences
  - Tries direct `json.loads`
  - Falls back to extracting first JSON array/object via regex

The parsed output is expected to be a list. Each element yields a `ClauseHighlight` with fields:
- `text`, `risk_level`, `risk_type`, `explanation`, `page`

### 3.3 Summary generation
If highlights exist, `build_summary(highlights)`:
- Builds another LLM chain with prompts:
  - `SUMMARY_SYSTEM`: 3–4 sentence summary + overall risk
  - `SUMMARY_HUMAN`: supplies `clauses_json`

The `clauses_json` is created from the first 40 highlights to control token size.

Parsing is done with `_safe_parse_json()`; returns:
- `summary` (string)
- `overall_risk` ("high"|"medium"|"low")

---

## 4) RAG Q&A (`backend/services/query.py`)

This is the part that implements classic embedding-based **retrieval augmented generation**.

### 4.1 Retrieval setup
`query_document(document_id, question)`:
1. Loads the vector store for the document:
   - `vs = get_vectorstore_for_doc(document_id)`
2. Creates a retriever:
   - `retriever = vs.as_retriever(search_kwargs={"k": 6})`

**What this means:**
- When invoked, the retriever embeds the user question using the same embedding function as ingestion.
- It then performs similarity search in the Chroma collection named `document_id`.
- It returns the top `k=6` most relevant stored chunk documents.

### 4.2 Context formatting
`format_docs(docs)` turns retrieved documents into a single context string:
- Joins each chunk with a delimiter:
  - `"\n\n---\n\n"`
- Each chunk is rendered as:
  - `[Page {d.metadata.get('page', '?')}]
{d.page_content}`

So the LLM receives page-tagged excerpts.

### 4.3 LLM configuration
Uses LangChain `ChatOpenAI` with:
- `base_url="https://genailab.tcs.in"`
- `model="gemini-2.5-pro"`
- `temperature=0`
- `api_key=os.getenv("OPENAI_API_KEY")`
- `http_client=client` where `client = httpx.Client(verify=False)`

### 4.4 Grounded answering chain (LCEL)
The chain is composed via LCEL pipe syntax:

1. Compute inputs:
   - `{"context": retriever | format_docs, "question": RunnablePassthrough()}`
2. Prompt:
   - `prompt = ChatPromptTemplate.from_messages([("system", QA_SYSTEM), ("human", QA_HUMAN)])`
3. LLM call:
   - `| llm | StrOutputParser()`

#### QA prompt behavior
- `QA_SYSTEM` requires:
  - Answer only using the provided excerpts
  - Be precise and cite clause language
  - If not found, say clearly
  - Also return a JSON array of relevant clauses under `source_clauses`
- `QA_HUMAN` includes:
  - `context` (retrieved excerpts)
  - the user `question`

### 4.5 Response parsing
After `raw = chain.invoke(question)`, it parses the output:
- `_safe_parse(raw)` removes optional markdown fences and then `json.loads`

If parsing fails, it falls back to:
- `answer = raw`
- `clauses = []`

If parsing succeeds:
- `answer = data.get("answer", raw)`
- `raw_clauses = data.get("source_clauses", [])`
- Each clause becomes a `ClauseHighlight` (with `page=c.get('page')`).

### 4.6 Output shape
Returns a `QueryResponse`:
- `answer` (string)
- `source_clauses` (list of `ClauseHighlight`)

---

## 5) FastAPI orchestration (`backend/api/routes.py` and `backend/main.py`)

### 5.1 `backend/main.py`
- Creates FastAPI app and CORS policy for Vite dev server.
- Ensures directories exist:
  - `UPLOAD_DIR` (default `./uploads`)
  - `CHROMA_PERSIST_DIR` (default `./chroma_db`)
- Registers router under `/api`

### 5.2 `backend/api/routes.py`
- `/upload`:
  - Validates `.pdf`
  - Writes file to `UPLOAD_DIR`
  - Calls `ingest_pdf(dest, file.filename)`
  - Returns `document_id`, filename, total_pages

- `/analyse/{document_id}`:
  - Calls `analyse_document(document_id)`
  - Returns `AnalysisResult` with all highlights + summary

- `/query`:
  - Calls `query_document(req.document_id, req.question)`
  - Returns `QueryResponse`

- `/debug/{document_id}`:
  - Calls `get_all_chunks(document_id)`
  - Returns chunk count and previews
  - Helps validate what was stored in Chroma

---

## 6) What is the “RAG model” here?

This project uses a hybrid approach:

1. **Retrieval + generation (true RAG)** for user Q&A:
   - Vector retrieval from Chroma (`vs.as_retriever(k=6)`)
   - Context injection into an LLM prompt
   - LLM answer + clause extraction from retrieved excerpts

2. **Full-chunk LLM extraction (non-retrieval)** for clause risk analysis:
   - The analyser iterates through *all* chunks
   - It does not use similarity search
   - It extracts clause risks and produces a summary

When someone asks “How does the RAG work?”, the critical logic is in `services/query.py`:
- question embedding → similarity retrieval → top-k context → LLM constrained to that context → structured JSON output.

---

## 7) Key implementation notes / potential pitfalls

1. **Per-document Chroma collections**
   - Collection name is `document_id`.
   - This isolates retrieval to a single uploaded contract.

2. **Chunk metadata is essential**
   - `page` is stored at ingestion time.
   - Query context explicitly shows `[Page X]` to the LLM.

3. **Two different LLM behaviors**
   - `analyse.py`: tries to find risky clauses across all chunks.
   - `query.py`: answers questions using only retrieved excerpts and additionally returns relevant clause snippets.

4. **Robust JSON parsing**
   - `analyse.py` includes `_safe_parse_json` with regex fallbacks.
   - `query.py` uses `_safe_parse` but assumes JSON is parseable after stripping fences.

5. **Security concern (hard-coded API key)**
   - `analyser.py` hard-codes an API key string.
   - For production, API keys should come from environment variables.

---

## 8) Quick reference: functions and responsibilities

- `ingest.py`
  - `extract_pages()` → page-level PDF text extraction
  - `ingest_pdf()` → chunking + metadata + `vectorstore.add_documents()` + sidecar json
  - `get_vectorstore_for_doc()` → returns per-document Chroma collection
  - `get_doc_metadata()` → returns filename + total_pages
  - `get_all_chunks()` → returns *all* stored chunks for a document

- `analyser.py`
  - `analyse_document()` → loads all chunks → extracts clause risks → summary
  - `analyse_chunks()` → LLM per chunk (JSON array of clause highlights)
  - `build_summary()` → LLM summary from extracted clauses

- `query.py`
  - `query_document()` → retrieval (`as_retriever(k=6)`) → LLM grounded answer → parse JSON

---

## Appendix: RAG prompt contract (what the LLM is told to do)

In `query.py`, the LLM is explicitly instructed to:
- Answer only using provided `context` excerpts
- If not present, state clearly
- Return strict JSON with:
  - `answer`
  - `source_clauses[]` containing text + risk fields + explanation + page

This is what makes the retrieval augmentation “work” in practice: the context passed to the LLM is limited to retrieved chunks.

