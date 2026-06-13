# [TCS AI Friday Season 2] - Back Office Automated Contract Review and Risk Highlighting Tool

## Project Overview

This is a **RAG (Retrieval-Augmented Generation)** based AI-powered contract review system that helps back office teams efficiently review contracts, extract critical clauses, and highlight risk areas. The solution combines **FastAPI** for the backend and **React** for the frontend to provide an interactive portal for contract analysis.

---

## Problem Statement

> **Back Office Automated Contract Review and Risk Highlighting Tool**
> 
> 
> Back office teams handle large volumes of contracts that require detailed review to identify risks, obligations, and key dates. Manual review is labor-intensive, prone to human error, and causes processing delays affecting business operations and compliance. Current software tools provide keyword search but lack deep semantic understanding. An AI-powered assistant that can read contracts, extract critical clauses, and highlight risk areas can significantly improve efficiency and reduce legal exposure.
> 
> ### Data Considerations:
> - Contracts in DOCX, PDF formats
> - Legal clause libraries for reference
> - Anonymized contract datasets for training
> - Preprocessing for text extraction and clause segmentation
> - Privacy compliance for sensitive contracts
> - Synthetic contract generation for testing
> 
> > Consider using synthetic or anonymized data where appropriate. Ensure data quality and relevance to the problem context.
> 
> ### SOLUTION EXPECTATIONS
> 
> An interactive portal where back office users upload contracts and receive AI-generated summaries of key clauses and risk highlights; integration with document management APIs; dashboard tracking contract review metrics; user feedback loop for improving extraction accuracy; demonstration includes multi-format upload and clause highlighting.
> 
> *Feel free to explore creative solutions that align with the problem context*

---

## ContractLens Features

| Feature | Detail |
|---|---|
| **PDF Upload** | Drag-and-drop or click to upload any contract PDF |
| **Clause Highlighting** | Auto-detects Liability, Termination, IP, Penalties, Auto-Renewal, Data Privacy, and 12+ risk types |
| **Risk Scoring** | Each clause is rated High / Medium / Low / Info |
| **Executive Summary** | AI-generated contract risk profile |
| **RAG Q&A** | Ask plain-English questions; answers cite relevant clauses |
| **Filter View** | Filter highlights by risk level |

---

## Architecture

```
frontend (React/Vite :5173)
    │
    │  POST /api/upload        ── PDF → ChromaDB (LangChain)
    │  GET  /api/analyse/{id}  ── All chunks → GPT-4o-mini risk labels
    │  POST /api/query         ── RAG retrieval → GPT-4o-mini answer
    ▼
backend (FastAPI :8000)
    ├── services/ingest.py     ── pdfplumber + LangChain splitter + ChromaDB
    ├── services/analyser.py   ── LangChain LCEL chains for clause analysis
    └── services/query.py      ── RAG retrieval chain
```

---

## Prerequisites

- Python 3.10+
- Node.js 18+
- An OpenAI API key

---

## Setup

### Option A — Shell script (macOS / Linux)
```bash
chmod +x setup.sh
./setup.sh
```

### Option B — Manual

#### Backend
```bash
cd backend
uv venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
uv pip install -r requirements.txt
# Also make .env — add OPENAI_API_KEY=sk-...
```

#### Frontend
```bash
cd frontend
npm install
```

---

## Running

**Terminal 1 — Backend:**
```bash
cd backend
source .venv/bin/activate
uvicorn main:app --reload --port 8000
```

**Terminal 2 — Frontend:**
```bash
cd frontend
npm run dev
```

**Open:** http://localhost:5173

---

## Screenshots

### Frontend Interface

#### Contract Upload Page
![Contract Upload Page](./screenshots/upload-page.png)


#### Analysis Results Dashboard
![Analysis Results Dashboard](./screenshots/analysis-results.png)


#### Query Documents View
![Risk Highlighting View](./screenshots/query-documents.png)


---

### Backend API

#### FastAPI Swagger Documentation
![API Endpoints](./screenshots/api-endpoints.png)

---

## Getting Started

### Backend Setup (FastAPI)

```bash
cd backend
python -m venv env
source env/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend Setup (React)

```bash
cd frontend
npm install
npm start
```

---

## Detailed Implementation

For a comprehensive breakdown of the solution implementation including:
- RAG architecture details
- Document preprocessing pipeline  
- Vector store implementation
- Risk detection logic
- API design patterns
- Frontend integration

📖 **Read the detailed guide**: [`SOLUTION_IMPLEMENTATION.md`](SOLUTION_IMPLEMENTATION.md)

---

## Usage Guide

1. **Upload Contract**: Navigate to the upload page and select your DOCX or PDF contract
2. **AI Analysis**: The system processes the contract using RAG
3. **Review Results**: View AI-generated summaries of key clauses
4. **Check Risks**: Review highlighted risk areas with explanations
5. **Provide Feedback**: Submit feedback to improve future accuracy

---

## Future Enhancements

- Integration with document management APIs (SharePoint, Google Drive)
- Multi-language contract support
- Advanced analytics and reporting
- Customizable risk categories
- Automated compliance checking
- Batch contract processing

---

## Event

**TCS AI Friday Season 2**

---

## Contact

- Email: satvik.shrivastava.exe@gmail.com
- LinkedIn: https://www.linkedin.com/in/xatvik

---

## Acknowledgments

- TCS for organizing AI Friday Season 2
- Open-source community for RAG libraries and tools