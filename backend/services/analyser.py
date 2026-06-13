"""
analyser.py — LLM-powered clause risk analysis.
Uses LangChain LCEL (pipe syntax) compatible with langchain==0.2.x
"""

import os
import json
import re
from typing import List

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.documents import Document

from models.schemas import ClauseHighlight, AnalysisResult
from services.ingest import get_all_chunks, get_vectorstore_for_doc, get_doc_metadata

import httpx 
client = httpx.Client(verify=False) 

load_dotenv()

# ── Risk analysis prompt ──────────────────────────────────────────────────────

RISK_SYSTEM = """You are an expert contract lawyer specialising in risk analysis for back-office procurement and service contracts.

Your job: given a contract text chunk, identify ALL risky or notable clauses.
Return ONLY a valid JSON array (no markdown, no preamble).

Each element must have:
- "text":        the exact clause text (or the most relevant sentence/phrase)
- "risk_level":  one of "high", "medium", "low", "info"
- "risk_type":   a short label such as "Liability Cap", "Termination", "IP Ownership",
                 "Indemnification", "Penalty Clause", "Auto-Renewal", "Governing Law",
                 "Confidentiality", "Payment Terms", "Force Majeure", "Data Privacy",
                 "Dispute Resolution", "Non-Compete", "Warranty Disclaimer"
- "explanation": 1–2 sentence plain-English explanation of why this is risky or notable
- "page":        integer page number from metadata (use 0 if unknown)

Rules:
- If a chunk has NO notable clauses return an empty array [].
- Do NOT invent text that is not in the chunk.
- Be thorough: a single chunk may have multiple clauses.
"""

RISK_HUMAN = """Contract chunk (page {page}):
---
{chunk}
---
Return the JSON array now."""

# ── Summary prompt ────────────────────────────────────────────────────────────

SUMMARY_SYSTEM = """You are a senior contracts analyst.
Given a list of flagged risk clauses, write:
1. A 3–4 sentence executive summary of the contract's overall risk profile.
2. Overall risk level: one of "high", "medium", "low".

Return ONLY valid JSON:
{{"summary": "...", "overall_risk": "high"|"medium"|"low"}}"""

SUMMARY_HUMAN = """Flagged clauses (JSON):
{clauses_json}

Return the JSON now."""


def _build_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0,
        api_key=os.getenv("OPENAI_API_KEY"),
    )

    # For TCS AI - 

    # return ChatOpenAI(
    #     base_url="https://genailab.tcs.in", 
    #     model="gemini-2.5-flash-lite",
    #     temperature=0,
    #     api_key=os.getenv("OPENAI_API_KEY"),
    #     http_client=client
    # )


def _safe_parse_json(raw: str) -> list | dict:
    """
    Robustly extract JSON from LLM output.
    Handles: markdown fences, leading prose, trailing prose.
    """
    raw = raw.strip()
    # Remove ```json ... ``` or ``` ... ``` fences
    raw = re.sub(r"^```(?:json)?[\s]*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"[\s]*```$", "", raw)
    raw = raw.strip()

    # Try direct parse first
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Extract first JSON array [...] from the string
    array_match = re.search(r"(\[.*\])", raw, re.DOTALL)
    if array_match:
        try:
            return json.loads(array_match.group(1))
        except json.JSONDecodeError:
            pass

    # Extract first JSON object {...}
    obj_match = re.search(r"(\{.*\})", raw, re.DOTALL)
    if obj_match:
        try:
            return json.loads(obj_match.group(1))
        except json.JSONDecodeError:
            pass

    raise ValueError(f"Could not parse JSON from LLM output: {raw[:200]}")

from concurrent.futures import ThreadPoolExecutor, as_completed

def _iter_batches(items, batch_size: int):
    for i in range(0, len(items), batch_size):
        yield items[i:i + batch_size]

def analyse_chunks(chunks: List[Document]) -> List[ClauseHighlight]:
    if not chunks:
        print("[analyser] WARNING: No chunks received — document may not have been ingested correctly.")
        return []

    # 1) Filter/normalize first (same skip logic as current code)
    filtered: List[Document] = [
        c for c in chunks
        if c.page_content and len(c.page_content.strip()) >= 40
    ]

    if not filtered:
        print("[analyser] Done. 0 highlights found across 0 filtered chunks.")
        return []

    print(f"[analyser] Starting analysis of {len(filtered)} filtered chunks...")

    llm = _build_llm()
    risk_prompt = ChatPromptTemplate.from_messages(
        [("system", RISK_SYSTEM), ("human", RISK_HUMAN)]
    )
    chain = risk_prompt | llm | StrOutputParser()

    # 2) Batch chunks (3 -> 1)
    BATCH_N = int(os.getenv("ANALYSIS_BATCH_N", "3"))  # default 3
    # 3) Parallelism
    MAX_WORKERS = int(os.getenv("ANALYSIS_MAX_WORKERS", "6"))

    def build_batch_text(batch: List[Document]) -> tuple[int, str]:
        # Choose a representative page: first non-empty chunk's page
        page0 = batch[0].metadata.get("page", 0)
        parts = []
        for idx, c in enumerate(batch, start=1):
            p = c.metadata.get("page", page0)
            t = c.page_content.strip()
            parts.append(f"=== Chunk {idx} (page {p}) ===\n{t}")
        return page0, "\n\n".join(parts)

    def analyse_one_batch(batch: List[Document]) -> List[ClauseHighlight]:
        page, combined = build_batch_text(batch)
        raw = chain.invoke({"page": page, "chunk": combined})
        items = _safe_parse_json(raw)

        if not isinstance(items, list):
            return []

        highlights_local: List[ClauseHighlight] = []
        for item in items:
            try:
                text = item.get("text", "").strip()
                if not text:
                    continue
                highlights_local.append(
                    ClauseHighlight(
                        text=text,
                        risk_level=item.get("risk_level", "info"),
                        risk_type=item.get("risk_type", "General"),
                        explanation=item.get("explanation", ""),
                        page=item.get("page") or page,
                    )
                )
            except Exception as item_err:
                print(f"[analyser] item parse error: {item_err} — item: {item}")
                continue
        return highlights_local

    batches = list(_iter_batches(filtered, BATCH_N))
    print(f"[analyser] Created {len(batches)} batches (batch_size={BATCH_N}).")

    highlights: List[ClauseHighlight] = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(analyse_one_batch, b) for b in batches]

        # Collect as they complete
        for i, fut in enumerate(as_completed(futures), start=1):
            try:
                res = fut.result()
                highlights.extend(res)
                print(f"[analyser] batch {i}/{len(batches)} done → {len(res)} highlights")
            except Exception as e:
                print(f"[analyser] batch {i}/{len(batches)} error: {e}")
                continue

    print(f"[analyser] Done. {len(highlights)} highlights found across {len(filtered)} chunks.")
    return highlights


def build_summary(highlights: List[ClauseHighlight]) -> tuple[str, str]:
    """Returns (summary_text, overall_risk)."""
    if not highlights:
        return "No significant risk clauses were detected in this document.", "low"

    llm = _build_llm()
    summary_prompt = ChatPromptTemplate.from_messages(
        [("system", SUMMARY_SYSTEM), ("human", SUMMARY_HUMAN)]
    )
    chain = summary_prompt | llm | StrOutputParser()

    clauses_json = json.dumps(
        [{"risk_level": h.risk_level, "risk_type": h.risk_type, "explanation": h.explanation}
         for h in highlights[:40]],  # cap tokens
        indent=2,
    )
    try:
        raw = chain.invoke({"clauses_json": clauses_json})
        data = _safe_parse_json(raw)
        return data.get("summary", ""), data.get("overall_risk", "medium")
    except Exception as e:
        print(f"[analyser] summary error: {e}")
        return "Summary generation failed.", "medium"


def analyse_document(document_id: str) -> AnalysisResult:
    meta = get_doc_metadata(document_id)
    filename = meta.get("filename", "unknown.pdf")
    total_pages = meta.get("total_pages", 0)

    chunks = get_all_chunks(document_id)
    highlights = analyse_chunks(chunks)
    summary, overall_risk = build_summary(highlights)

    # Deduplicate very similar texts
    seen: set[str] = set()
    unique: List[ClauseHighlight] = []
    for h in highlights:
        key = h.text[:80]
        if key not in seen:
            seen.add(key)
            unique.append(h)

    return AnalysisResult(
        document_id=document_id,
        filename=filename,
        summary=summary,
        overall_risk=overall_risk,
        highlights=unique,
        total_pages=total_pages,
    )