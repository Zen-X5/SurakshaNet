#!/usr/bin/env python3
"""Ingest local `flood-data` files into Pinecone using HuggingFace embeddings.

Usage:
  python ingest_to_pinecone.py --index surakshanet-flood-kb

Environment variables required:
    PINECONE_API_KEY - Pinecone API key

Optional environment variables:
    PINECONE_CLOUD - Override serverless cloud for index creation (default: aws)
    PINECONE_REGION - Override serverless region for index creation (default: us-east-1)

The script will:
 - Walk the `flood-data` folder adjacent to this script
 - Chunk each text file into ~1100 char chunks (uses existing chunker)
 - Create embeddings via a local sentence-transformer model
 - Create a Pinecone index (if missing) using detected embedding dimension
 - Upsert chunks with metadata (source, doc_id, chunk_id, region_tags, ingest_date)
"""
from __future__ import annotations

import argparse
import datetime
import os
import sys
import time
from typing import List

try:
    from pinecone import Pinecone, ServerlessSpec
    from sentence_transformers import SentenceTransformer
except Exception as exc:  # pragma: no cover - helpful message
    print("Missing dependencies. Please install requirements:")
    print("  pip install -r ai-engine/prediction-agent/requirements.txt")
    raise

from forecast_agent import chunk_text, slugify


DEFAULT_INDEX = "surakshanet-flood-kb"
DEFAULT_DIR = os.path.join(os.path.dirname(__file__), "flood-data")

GUWAHATI_LOCALITIES = {
    "hatigaon",
    "beltola",
    "rukminigaon",
    "anil_nagar",
    "zoo_road",
    "chandmari",
    "maligaon",
    "jalukbari",
    "panjabari",
    "noonmati",
    "bharalumukh",
    "six_mile",
    "khanapara",
    "geetanagar",
    "nabin_nagar",
}


def detect_region_tags(filename: str) -> List[str]:
    lower = filename.lower()
    tags = ["assam"]
    if "guwahati" in lower:
        tags.append("guwahati")
    if "assam" in lower:
        tags.append("assam")
    if "meghalaya" in lower:
        tags.append("meghalaya")
    if "cherrapunji" in lower or "cherrap" in lower:
        tags.append("cherrapunji")

    base_name = os.path.splitext(os.path.basename(filename))[0].lower()
    normalized = base_name.replace("-", "_")
    if normalized in GUWAHATI_LOCALITIES:
        tags.extend(["guwahati", normalized])

    return sorted(set(tags))


def make_metadata(source, doc_id, chunk_index, region_tags):
    return {
        "source": source,
        "doc_id": doc_id,
        "chunk_id": f"c{chunk_index:04d}",
        "region_tags": region_tags,
        "ingest_date": datetime.datetime.utcnow().isoformat() + "Z",
    }


def gather_documents(src_dir: str):
    files = []
    if not os.path.isdir(src_dir):
        print(f"Knowledge base directory not found: {src_dir}")
        return files

    for root, _, filenames in os.walk(src_dir):
        for fn in sorted(filenames):
            if not fn.lower().endswith(".txt"):
                continue
            path = os.path.join(root, fn)
            with open(path, "r", encoding="utf-8") as fh:
                text = fh.read()
            files.append((fn, path, text))
    return files


def embed_batches(texts: List[str], model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
    model = SentenceTransformer(model_name)
    vectors = model.encode(texts, normalize_embeddings=True, batch_size=min(32, len(texts) or 1))
    return [vector.tolist() for vector in vectors]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", default=os.getenv("PINECONE_INDEX", DEFAULT_INDEX))
    parser.add_argument("--dir", default=os.getenv("KB_DIR", DEFAULT_DIR))
    parser.add_argument("--model", default=os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2"))
    parser.add_argument("--cloud", default=os.getenv("PINECONE_CLOUD", "aws"))
    parser.add_argument("--region", default=os.getenv("PINECONE_REGION", "us-east-1"))
    parser.add_argument("--batch", type=int, default=32)
    args = parser.parse_args()

    pinecone_key = os.getenv("PINECONE_API_KEY")

    if not pinecone_key:
        print("ERROR: PINECONE_API_KEY must be set in environment")
        sys.exit(1)

    print("Initializing Pinecone...")
    client = Pinecone(api_key=pinecone_key)

    index_name = args.index
    existing = [item["name"] if isinstance(item, dict) else getattr(item, "name", str(item)) for item in client.list_indexes()]
    print("Existing Pinecone indexes:", existing)

    docs = gather_documents(args.dir)
    if not docs:
        print("No documents found to ingest.")
        sys.exit(0)

    # Prepare a simple queue of chunks
    items = []  # tuples of (id, text, metadata)
    for filename, path, text in docs:
        doc_id = slugify(os.path.splitext(filename)[0])
        region_tags = detect_region_tags(filename)
        chunks = chunk_text(text)
        for idx, chunk in enumerate(chunks):
            cid = f"{doc_id}__c{idx:04d}"
            metadata = make_metadata(filename, doc_id, idx, region_tags)
            items.append((cid, chunk, metadata))

    if not items:
        print("No chunks extracted from KB files.")
        sys.exit(0)

    # Get a sample embedding to determine dimension if index doesn't exist
    sample_texts = [items[i][1] for i in range(min(2, len(items)))]
    sample_vectors = embed_batches(sample_texts, model_name=args.model)
    dim = len(sample_vectors[0])
    print(f"Detected embedding dimension {dim} using model {args.model}")

    if index_name not in existing:
        print(f"Creating Pinecone serverless index '{index_name}' with dim={dim} ({args.cloud}/{args.region})...")
        client.create_index(
            name=index_name,
            dimension=dim,
            metric="cosine",
            spec=ServerlessSpec(cloud=args.cloud, region=args.region),
        )
        time.sleep(5)

    idx = client.Index(index_name)

    # Upsert in batches
    batch_size = max(1, min(args.batch, 100))
    print(f"Upserting {len(items)} chunks in batches of {batch_size}...")
    for i in range(0, len(items), batch_size):
        batch = items[i : i + batch_size]
        texts = [t for (_, t, _) in batch]
        vectors = embed_batches(texts, model_name=args.model)
        upsert_payload = []
        for (elem, vec) in zip(batch, vectors):
            cid, chunk_text_val, metadata = elem
            # attach short excerpt for UI use
            excerpt = chunk_text_val.strip().replace("\n", " ")
            if len(excerpt) > 800:
                excerpt = excerpt[:797].rstrip() + "..."
            payload = dict(metadata)
            payload["text"] = excerpt
            upsert_payload.append((cid, vec, payload))

        idx.upsert(vectors=upsert_payload)
        print(f"Upserted batch {i // batch_size + 1} ({len(upsert_payload)} items)")
        time.sleep(0.5)

    print("Ingestion complete. You can now query Pinecone for retrieval.")


if __name__ == "__main__":
    main()
