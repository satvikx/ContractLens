"""
query.py — RAG question-answering over an ingested contract.

Some Monkey Patches are used for TCS AI issues. 

"""

import os
import json
import re
from typing import List

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

from models.schemas import ClauseHighlight, QueryResponse
from services.ingest import get_vectorstore_for_doc
import httpx
load_dotenv()

QA_SYSTEM = """You are a contracts analyst AI.
Answer the user's question using ONLY the provided contract excerpts.
Be precise and cite clause language where relevant.
If the answer is not in the excerpts, say so clearly.

After your answer, identify any clauses in the excerpts that are directly relevant
and return them as a JSON array under the key "source_clauses".

Format your entire response as valid JSON:
{{
  "answer": "...",
  "source_clauses": [
    {{
      "text": "exact clause text",
      "risk_level": "high"|"medium"|"low"|"info",
      "risk_type": "label",
      "explanation": "why relevant",
      "page": <int>
    }}
  ]
}}
"""

QA_HUMAN = """Contract excerpts:
{context}

Question: {question}
"""
import httpx 
client = httpx.Client(verify=False) 
async_client = httpx.AsyncClient(verify=False)


def _safe_parse(raw: str) -> dict:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"```$", "", raw)
    return json.loads(raw.strip())


def query_document(document_id: str, question: str) -> QueryResponse:
    vs = get_vectorstore_for_doc(document_id)
    retriever = vs.as_retriever(search_kwargs={"k": 6})

    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0,
        api_key=os.getenv("OPENAI_API_KEY"),
    )
    
    # TCS AI

    # llm = ChatOpenAI(
    #     base_url="https://genailab.tcs.in", 
    #     model="gemini-2.5-flash-lite",
    #     temperature=0,
    #     api_key=os.getenv("OPENAI_API_KEY"),
    #     http_client=client
    # )

    prompt = ChatPromptTemplate.from_messages(
        [("system", QA_SYSTEM), ("human", QA_HUMAN)]
    )

    def format_docs(docs):
        return "\n\n---\n\n".join(
            f"[Page {d.metadata.get('page', '?')}]\n{d.page_content}" for d in docs
        )

    chain = (
        {"context": retriever | format_docs, "question": RunnablePassthrough()}
        | prompt
        | llm
        | StrOutputParser()
    )

    raw = chain.invoke(question)

    try:
        data = _safe_parse(raw)
        answer = data.get("answer", raw)
        raw_clauses = data.get("source_clauses", [])
        clauses: List[ClauseHighlight] = []
        for c in raw_clauses:
            try:
                clauses.append(
                    ClauseHighlight(
                        text=c.get("text", ""),
                        risk_level=c.get("risk_level", "info"),
                        risk_type=c.get("risk_type", "General"),
                        explanation=c.get("explanation", ""),
                        page=c.get("page"),
                    )
                )
            except Exception:
                continue
    except Exception:
        answer = raw
        clauses = []

    return QueryResponse(answer=answer, source_clauses=clauses)
