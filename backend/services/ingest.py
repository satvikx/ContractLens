"""
ingest.py — PDF → text chunks → ChromaDB

Some Monkey Patches are used for TCS AI issues.
"""
import ssl
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
ssl._create_default_https_context = ssl._create_unverified_context

_original_request = requests.sessions.Session.request

def patched_request(self, method, url, *args, **kwargs):
    kwargs["verify"] = False
    return _original_request(self, method, url, *args, **kwargs)

requests.sessions.Session.request = patched_request

# imports after patch
from langchain_openai import OpenAIEmbeddings


import os
import uuid
import json
from pathlib import Path
from typing import List, Tuple

import pdfplumber
from dotenv import load_dotenv

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma

import httpx
import os 
import ssl

os.environ["TIKTOKEN_CACHE_DIR"] = "./tiktoken_cache"

load_dotenv()

CHROMA_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 1000))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 150))


sync_client = httpx.Client(verify=False)
async_client = httpx.AsyncClient(verify=False)

def _get_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model="text-embedding-3-small",
        api_key=os.getenv("OPENAI_API_KEY"),
    )

    # return OpenAIEmbeddings(
    #     base_url="https://genailab.tcs.in", 
    #     model="azure/genailab-maas-text-embedding-3-large", 
    #     api_key=os.getenv("OPENAI_API_KEY"),
    #     http_client=sync_client
    # )

def _get_vectorstore(collection_name: str) -> Chroma:
    return Chroma(
        collection_name=collection_name,
        embedding_function=_get_embeddings(),
        persist_directory=CHROMA_DIR,
    )
 
 
def extract_pages(pdf_path: str) -> List[Tuple[int, str]]:
    """Return list of (page_number, text) tuples."""
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append((i, text))
    return pages
 
 
def ingest_pdf(pdf_path: str, filename: str) -> Tuple[str, int]:
    """
    Ingest a PDF into ChromaDB.
    Returns (document_id, total_pages).
    """
    document_id = str(uuid.uuid4())
    pages = extract_pages(pdf_path)
    total_pages = len(pages)
 
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
 
    docs: List[Document] = []
    for page_num, page_text in pages:
        chunks = splitter.split_text(page_text)
        for chunk in chunks:
            docs.append(
                Document(
                    page_content=chunk,
                    metadata={
                        "document_id": document_id,
                        "filename": filename,
                        "page": page_num,
                    },
                )
            )
 
    vectorstore = _get_vectorstore(collection_name=document_id)
    vectorstore.add_documents(docs)
 
    # Persist metadata sidecar so we can look up doc info later
    meta_path = Path(CHROMA_DIR) / f"{document_id}.json"
    meta_path.write_text(
        json.dumps({"document_id": document_id, "filename": filename, "total_pages": total_pages})
    )
 
    return document_id, total_pages
 
 
def get_vectorstore_for_doc(document_id: str) -> Chroma:
    return _get_vectorstore(collection_name=document_id)
 
 
def get_doc_metadata(document_id: str) -> dict:
    meta_path = Path(CHROMA_DIR) / f"{document_id}.json"
    if meta_path.exists():
        return json.loads(meta_path.read_text())
    return {}
 
 
def get_all_chunks(document_id: str) -> List[Document]:
    """
    Retrieve EVERY chunk stored for a document using ChromaDB's .get()
    (no embedding search — returns all records in the collection directly).
    """
    import chromadb
 
    client = chromadb.PersistentClient(path=CHROMA_DIR)
 
    try:
        collection = client.get_collection(name=document_id)
    except Exception as e:
        raise ValueError(f"Collection '{document_id}' not found in ChromaDB: {e}")
 
    # .get() with no filter returns everything; include_embeddings=False is faster
    result = collection.get(include=["documents", "metadatas"])
 
    docs: List[Document] = []
    for text, meta in zip(result["documents"], result["metadatas"]):
        if text and text.strip():
            docs.append(Document(page_content=text, metadata=meta or {}))
 
    print(f"[ingest] get_all_chunks: retrieved {len(docs)} chunks for doc {document_id}")
    return docs