"""Streamlit user interface for DocuPilot AI."""
from __future__ import annotations

import os

import requests
import streamlit as st

API_URL = os.getenv("DOCUPILOT_API_URL", "http://127.0.0.1:8000").rstrip("/")
TIMEOUT = 60

st.set_page_config(page_title="DocuPilot AI", page_icon="📚", layout="wide")
st.title("📚 DocuPilot AI")
st.caption("Document intelligence · Source-grounded answers · Document comparison")


def api_request(method: str, path: str, **kwargs):
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=TIMEOUT, **kwargs)
        response.raise_for_status()
        if response.status_code == 204:
            return {"success": True}
        return response.json()
    except requests.RequestException as exc:
        detail = "The API is unavailable. Start the FastAPI service and try again."
        if getattr(exc, "response", None) is not None:
            try:
                detail = exc.response.json().get("detail", detail)
            except ValueError:
                pass
        st.error(detail)
        return None


def refresh_documents():
    return api_request("GET", "/documents") or []


def document_options(items: list[dict]) -> dict[str, str]:
    return {f"{item['filename']} · {item['id'][:8]}": item["id"] for item in items}


documents = refresh_documents()
retrieval_status = api_request("GET", "/retrieval/status") or {}
with st.sidebar:
    st.subheader("Workspace")
    st.metric("Documents", len(documents))
    st.caption("Local-first storage. Your uploaded documents stay on this machine.")
    health = api_request("GET", "/health")
    if health:
        st.success("API connected")
        st.caption(f"Indexed chunks: {health.get('chunks', 0)}")
    else:
        st.warning("API connection unavailable")
    st.divider()
    st.subheader("Retrieval engine")
    st.caption(f"BM25 indexed chunks: {retrieval_status.get('total_chunks', 0)}")
    st.caption(f"Semantic vectors: {retrieval_status.get('embedded_chunks', 0)}")
    if retrieval_status.get("semantic_configured"):
        st.success(f"Embeddings ready to build · {retrieval_status.get('embedding_model')}")
    else:
        st.info("Semantic search is optional. Configure an embedding API key to enable it.")

tabs = st.tabs(["Overview", "Documents", "AI Assistant", "Search", "Compare", "Reports", "Settings"])

with tabs[0]:
    col1, col2, col3 = st.columns(3)
    col1.metric("Uploaded documents", len(documents))
    col2.metric("Indexed chunks", sum(int(item.get("chunk_count", 0)) for item in documents))
    col3.metric("Storage mode", "Local")
    st.subheader("Recent documents")
    if documents:
        st.dataframe(
            [{"Name": d["filename"], "Source units": d["page_count"], "Chunks": d["chunk_count"], "Uploaded": d["uploaded_at"][:19]} for d in documents[:8]],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Upload a PDF, DOCX, TXT or Markdown file in the Documents tab to get started.")

with tabs[1]:
    st.subheader("Upload documents")
    uploads = st.file_uploader("Choose PDF, DOCX, TXT or Markdown files", type=["pdf", "docx", "txt", "md"], accept_multiple_files=True)
    if st.button("Upload selected files", type="primary", disabled=not uploads):
        progress = st.progress(0)
        for index, uploaded in enumerate(uploads, start=1):
            result = api_request(
                "POST", "/documents/upload",
                files={"file": (uploaded.name, uploaded.getvalue(), uploaded.type or "application/octet-stream")},
            )
            if result:
                label = "Already indexed" if result.get("duplicate") else "Indexed"
                st.success(f"{label}: {result['filename']} ({result['chunk_count']} chunks)")
            progress.progress(index / len(uploads))
        st.rerun()
    st.divider()
    documents = refresh_documents()
    for doc in documents:
        with st.container(border=True):
            left, right = st.columns([5, 1])
            left.markdown(f"**{doc['filename']}**")
            left.caption(f"{doc['page_count']} source units · {doc['chunk_count']} chunks · {doc['size_bytes']:,} bytes")
            if right.button("Delete", key=f"delete-{doc['id']}"):
                result = api_request("DELETE", f"/documents/{doc['id']}")
                if result is not None:
                    st.success("Document deleted.")
                    st.rerun()
            if retrieval_status.get("semantic_configured"):
                if st.button("Build / refresh semantic index", key=f"embed-{doc['id']}"):
                    indexed = api_request("POST", f"/documents/{doc['id']}/embeddings")
                    if indexed:
                        st.success(f"Embedded {indexed['embedded_chunks']} chunks.")
                        st.rerun()
            with st.expander("Preview extracted text"):
                if st.button("Load first 5 chunks", key=f"preview-{doc['id']}"):
                    preview = api_request("GET", f"/documents/{doc['id']}/chunks", params={"limit": 5, "offset": 0})
                    if preview:
                        st.caption(f"Showing {len(preview['results'])} of {preview['total_chunks']} chunks")
                        for chunk in preview["results"]:
                            location = chunk.get("source_location") or f"Page {chunk['page_number']}"
                            st.markdown(f"**{location} · Chunk {chunk['chunk_index'] + 1}**")
                            st.write(chunk["content"])

with tabs[2]:
    st.subheader("Ask your documents")
    st.caption("Answers are grounded in retrieved excerpts. Without an LLM key, the app returns source excerpts rather than inventing a generated answer.")
    question = st.text_area("Your question", placeholder="What are the payment terms in the uploaded agreement?", height=100)
    top_k = st.slider("Number of source passages", min_value=1, max_value=10, value=5)
    qa_mode = st.selectbox("Retrieval strategy", ["bm25", "semantic", "hybrid"], key="qa-retrieval-mode")
    qa_options = document_options(refresh_documents())
    qa_selected = st.multiselect(
        "Limit answers to selected documents (leave empty to search all)",
        options=list(qa_options),
        key="qa-document-filter",
    )
    if st.button("Ask DocuPilot", type="primary", disabled=len(question.strip()) < 2):
        payload = {"question": question, "top_k": top_k, "retrieval_mode": qa_mode}
        if qa_selected:
            payload["document_ids"] = [qa_options[name] for name in qa_selected]
        result = api_request("POST", "/chat/ask", json=payload)
        if result:
            st.markdown(result["answer"])
            st.caption(f"Answer mode: {result['mode']}")
            retrieval = result.get("retrieval", {})
            st.caption(f"Retrieval: {retrieval.get('actual_mode', 'bm25')}")
            if retrieval.get("fallback_reason"):
                st.warning(retrieval["fallback_reason"])
            for citation in result.get("citations", []):
                location = citation.get("source_location") or f"page {citation['page_number']}"
                with st.expander(f"[{citation['source_id']}] {citation['filename']} · {location}"):
                    st.write(citation["excerpt"])

with tabs[3]:
    st.subheader("Search document passages")
    search_query = st.text_input("Search terms", placeholder="termination notice period")
    search_limit = st.slider("Maximum results", 1, 20, 5, key="search-limit")
    search_mode = st.selectbox("Retrieval strategy", ["bm25", "semantic", "hybrid"], key="search-retrieval-mode")
    search_options = document_options(refresh_documents())
    search_selected = st.multiselect(
        "Search within selected documents (leave empty to search all)",
        options=list(search_options),
        key="search-document-filter",
    )
    if st.button("Search", disabled=len(search_query.strip()) < 2):
        payload = {"query": search_query, "limit": search_limit, "retrieval_mode": search_mode}
        if search_selected:
            payload["document_ids"] = [search_options[name] for name in search_selected]
        result = api_request("POST", "/search", json=payload)
        if result:
            st.write(f"{result['result_count']} matching passages")
            retrieval = result.get("retrieval", {})
            st.caption(f"Requested: {retrieval.get('requested_mode', 'bm25')} · Used: {retrieval.get('actual_mode', 'bm25')}")
            if retrieval.get("fallback_reason"):
                st.warning(retrieval["fallback_reason"])
            for item in result["results"]:
                with st.container(border=True):
                    location = item.get("source_location") or f"page {item['page_number']}"
                    st.markdown(f"**{item['filename']} · {location}**")
                    st.write(item["excerpt"])

with tabs[4]:
    st.subheader("Compare documents")
    documents = refresh_documents()
    if len(documents) < 2:
        st.info("Upload at least two documents to compare them.")
    else:
        choices = {f"{item['filename']} ({item['id'][:8]})": item["id"] for item in documents}
        names = list(choices)
        first_name = st.selectbox("First document", names, key="compare-first")
        second_options = [name for name in names if name != first_name]
        second_name = st.selectbox("Second document", second_options, key="compare-second")
        if st.button("Compare documents", type="primary"):
            result = api_request("POST", "/documents/compare", json={
                "first_document_id": choices[first_name],
                "second_document_id": choices[second_name],
            })
            if result:
                st.metric("Lexical overlap estimate", f"{result['similarity_estimate']:.0%}")
                st.caption(result["method"])
                left, right = st.columns(2)
                left.markdown("**Terms only in first document**")
                left.write(", ".join(result["terms_only_in_first"]) or "None")
                right.markdown("**Terms only in second document**")
                right.write(", ".join(result["terms_only_in_second"]) or "None")
                st.markdown("**Shared terms**")
                st.write(", ".join(result["shared_terms"]) or "None")
                st.warning("This is a lexical comparison, not a legal or semantic conclusion. Review the passages before making decisions.")
                st.code(result["report_id"])
                st.link_button("Download HTML report", f"{API_URL}/reports/{result['report_id']}/export?format=html")
                st.link_button("Download PDF report", f"{API_URL}/reports/{result['report_id']}/export?format=pdf")

with tabs[5]:
    st.subheader("Saved reports")
    report_id = st.text_input("Report ID")
    if st.button("Open report", disabled=len(report_id.strip()) < 8):
        report = api_request("GET", f"/reports/{report_id.strip()}")
        if report:
            st.json(report["payload"])
            st.link_button("Download HTML report", f"{API_URL}/reports/{report_id.strip()}/export?format=html")
            st.link_button("Download PDF report", f"{API_URL}/reports/{report_id.strip()}/export?format=pdf")

with tabs[6]:
    st.subheader("Settings")
    st.write(f"API endpoint: `{API_URL}`")
    st.write("Document storage is local to the API host.")
    st.write("LLM mode is configured on the API server with environment variables.")
    st.info("BM25 search and DOCX/PDF text extraction do not require API keys. Semantic search, generated answers and OCR are optional provider/system features configured on the API server.")
