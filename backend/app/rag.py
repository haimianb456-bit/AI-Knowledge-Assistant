"""本地 RAG：FastEmbed 多语言本地 Embedding + Chroma 持久化向量库。"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .config import CHROMA_PATH, EMBEDDING_MODEL, RAG_TOP_K, RAG_CHUNK_SIZE, RAG_CHUNK_OVERLAP

_client = None
_collection = None
_embedder = None


def _resources():
    global _client, _collection, _embedder
    if _client is None:
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError("缺少 chromadb，请在 backend 虚拟环境执行 pip install -r requirements.txt。") from exc
        CHROMA_PATH.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(CHROMA_PATH))
        _collection = _client.get_or_create_collection(
            name="knowledge_documents",
            metadata={"hnsw:space": "cosine"},
        )
    if _embedder is None:
        try:
            from fastembed import TextEmbedding
        except ImportError as exc:
            raise RuntimeError("缺少 fastembed，请在 backend 虚拟环境执行 pip install -r requirements.txt。") from exc
        try:
            _embedder = TextEmbedding(model_name=EMBEDDING_MODEL)
        except ValueError as exc:
            supported = TextEmbedding.list_supported_models()
            names = [item.get("model") for item in supported if isinstance(item, dict)]
            raise RuntimeError(
                f"Embedding 模型配置不受当前 FastEmbed 支持：{EMBEDDING_MODEL}。"
                f"请使用受支持模型，例如 sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2。"
            ) from exc
    return _collection, _embedder


def split_text(text: str) -> list[str]:
    """按 Markdown 二级标题优先切分，尽量保持完整业务章节。"""
    text = re.sub(r"\r\n?", "\n", text).strip()
    if not text:
        return []

    # 提取文档一级标题，作为后续片段的上下文。
    title_match = re.search(r"(?m)^#\s+(.+)$", text)
    document_title = title_match.group(1).strip() if title_match else ""

    # 优先按照 Markdown 二级标题划分章节。
    sections = re.split(r"(?m)(?=^##\s+)", text)

    chunks: list[str] = []

    for section in sections:
        section = section.strip()
        if not section:
            continue

        # 避免每个片段重复携带完整一级标题。
        if document_title:
            section = re.sub(
                r"(?m)^#\s+.+\n?",
                "",
                section,
                count=1,
            ).strip()

        if not section:
            continue

        prefix = f"文档标题：{document_title}\n" if document_title else ""
        paragraphs = [
            p.strip()
            for p in re.split(r"\n\s*\n", section)
            if p.strip()
        ]

        current = prefix

        for paragraph in paragraphs:
            candidate = (
                f"{current}\n\n{paragraph}"
                if current else paragraph
            )

            if len(candidate) <= RAG_CHUNK_SIZE:
                current = candidate
                continue

            if current.strip() and current.strip() != prefix.strip():
                chunks.append(current.strip())

            # 超长段落按字符窗口切分。
            if len(paragraph) > RAG_CHUNK_SIZE:
                start = 0
                while start < len(paragraph):
                    end = start + RAG_CHUNK_SIZE
                    piece = paragraph[start:end].strip()
                    if piece:
                        chunks.append((prefix + piece).strip())
                    start += max(
                        1,
                        RAG_CHUNK_SIZE - RAG_CHUNK_OVERLAP,
                    )
                current = prefix
            else:
                current = f"{prefix}{paragraph}".strip()

        if current.strip() and current.strip() != prefix.strip():
            chunks.append(current.strip())

    return chunks


def ingest_document( 
    doc_id: str,
    filename: str,
    text: str,
    category: str = "uncategorized",) -> int:
    chunks = split_text(text)
    if not chunks:
        raise ValueError("文件没有可用于建立知识库的文本内容。")
    collection, model = _resources()
    vectors = [vector.tolist() for vector in model.embed(chunks)]
    ids = [f"{doc_id}-{i}" for i in range(len(chunks))]
    metadatas = [{"doc_id": doc_id,
        "filename": filename,
        "chunk_index": i,
        "category": category,} for i in range(len(chunks))]
    collection.add(ids=ids, documents=chunks, embeddings=vectors, metadatas=metadatas)
    return len(chunks)


def delete_document_vectors(doc_id: str) -> None:
    collection, _ = _resources()
    collection.delete(where={"doc_id": doc_id})




def retrieve(
    query: str,
    top_k: int | None = None,
    category: str | None = None,
    distance_threshold: float = 0.58,
) -> list[dict[str, Any]]:
    collection, model = _resources()

    if collection.count() == 0:
        return []

    vector = [next(model.query_embed(query)).tolist()]

    query_kwargs = {
        "query_embeddings": vector,
        "n_results": min(top_k or RAG_TOP_K, collection.count()),
        "include": ["documents", "metadatas", "distances"],
    }

    if category:
        query_kwargs["where"] = {"category": category}

    result = collection.query(**query_kwargs)

    sources = []

    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]

    for doc, meta, distance in zip(documents, metadatas, distances):
        distance = float(distance)
        print(f"[RAG DEBUG] 文件: {meta.get('filename')} | 距离: {distance:.4f}")

        # 过滤距离过大的低相关度结果
        if distance > distance_threshold:
            continue

        sources.append({
            "filename": meta.get("filename", "未知文件"),
            "chunk_index": int(meta.get("chunk_index", 0)),
            "content": doc,
            "distance": round(distance, 4),
        })

    return sources




def extract_text(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in {".md", ".markdown", ".txt", ".csv", ".json", ".py", ".js", ".ts", ".html", ".css"}:
        for encoding in ("utf-8-sig", "gb18030"):
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise ValueError("文本文件编码无法识别，请转换为 UTF-8 后上传。")
    if suffix == ".pdf":
        from pypdf import PdfReader
        import io
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        from docx import Document
        import io
        document = Document(io.BytesIO(data))
        return "\n\n".join(p.text for p in document.paragraphs)
    raise ValueError("暂不支持该文件类型。请上传 Markdown、TXT、PDF 或 DOCX 文件。")
