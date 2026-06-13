import os
import shutil
from pathlib import Path

from fastapi import APIRouter, File, UploadFile, HTTPException

from models.schemas import AnalysisResult, QueryRequest, QueryResponse, UploadResponse
from services.ingest import ingest_pdf, get_all_chunks, get_doc_metadata
from services.analyser import analyse_document
from services.query import query_document

router = APIRouter()

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "./uploads"))


@router.post("/upload", response_model=UploadResponse)
async def upload_contract(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    dest = UPLOAD_DIR / file.filename
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        document_id, total_pages = ingest_pdf(str(dest), file.filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")

    return UploadResponse(
        document_id=document_id,
        filename=file.filename,
        total_pages=total_pages,
        message="Document ingested successfully. Ready for analysis.",
    )


@router.get("/debug/{document_id}")
async def debug_document(document_id: str):
    """
    Diagnostic endpoint — shows exactly what chunks are stored in ChromaDB
    for this document. Use this to verify ingestion before calling /analyse.
    """
    try:
        meta = get_doc_metadata(document_id)
        chunks = get_all_chunks(document_id)
        return {
            "document_id": document_id,
            "metadata": meta,
            "chunk_count": len(chunks),
            "first_3_chunks": [
                {"page": c.metadata.get("page"), "text_preview": c.page_content[:200]}
                for c in chunks[:3]
            ],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/analyse/{document_id}", response_model=AnalysisResult)
async def analyse_contract(document_id: str):
    try:
        result = analyse_document(document_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")
    return result


@router.post("/query", response_model=QueryResponse)
async def query_contract(req: QueryRequest):
    try:
        result = query_document(req.document_id, req.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {e}")
    return result