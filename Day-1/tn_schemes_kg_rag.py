import hashlib
import os
import re
from pathlib import Path
from typing import Literal

import networkx as nx
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_neo4j import GraphCypherQAChain, Neo4jGraph
from langchain_openai import ChatOpenAI
from langchain_text_splitters import RecursiveCharacterTextSplitter
from neo4j import GraphDatabase, TrustAll, TrustSystemCAs
from neo4j.exceptions import AuthError
from pydantic import BaseModel, Field

load_dotenv(override=True)

TARGET_URL = "https://www.tn.gov.in/scheme_list.php?dep_id=Mg=="
CACHE_DIR = Path("tn_scheme_cache")
_SAFE_LABEL_RE = re.compile(r"[^A-Za-z0-9_]")


# ---------------------------------------------------------------------------
# Step 1: Fetch & Chunk Scheme Pages (with local cache fallback)
# ---------------------------------------------------------------------------
def fetch_scheme_documents(url: str = TARGET_URL, max_detail_links: int = 20) -> list[Document]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
    }
    verify_ssl = os.getenv("VERIFY_SSL", "true").lower() != "false"
    cached_html = CACHE_DIR / "scheme_list.html"

    try:
        resp = requests.get(url, headers=headers, timeout=20, verify=verify_ssl)
        resp.raise_for_status()
        html_text = resp.text
        cached_html.write_text(html_text, encoding="utf-8")
    except Exception as exc:
        if cached_html.exists():
            print(f"Live fetch failed ({exc}); using cached {cached_html}.")
            html_text = cached_html.read_text(encoding="utf-8")
        else:
            raise RuntimeError(
                f"Could not fetch {url} ({exc}). Save the page HTML to "
                f"'{cached_html}' and re-run."
            ) from exc

    soup = BeautifulSoup(html_text, "html.parser")
    raw_docs: list[Document] = []

    rows = soup.select("table tr")
    if rows:
        lines = []
        for tr in rows:
            cells = [
                re.sub(r"\s+", " ", td.get_text(" ", strip=True))
                for td in tr.find_all(["th", "td"])
            ]
            cells = [c for c in cells if c]
            if cells:
                lines.append(" | ".join(cells))
        if lines:
            raw_docs.append(
                Document(
                    page_content="Schemes Table:\n" + "\n".join(lines),
                    metadata={"source": url, "doc_id": "tn_schemes_table"},
                )
            )

    listing_text = re.sub(r"\n{3,}", "\n\n", soup.get_text("\n", strip=True))
    raw_docs.append(
        Document(
            page_content=listing_text,
            metadata={"source": url, "doc_id": "tn_schemes_listing"},
        )
    )

    seen: set[str] = set()
    fetched = 0
    for a in soup.find_all("a", href=True):
        href = requests.compat.urljoin(url, a["href"])
        if "tn.gov.in" not in href or href == url or href in seen or href.lower().endswith(".pdf"):
            continue
        if not any(k in href.lower() for k in ("scheme", "dep_id", "view", "detail")):
            continue
        seen.add(href)
        try:
            r = requests.get(href, headers=headers, timeout=15, verify=verify_ssl)
            r.raise_for_status()
            sub_text = re.sub(
                r"\n{3,}", "\n\n", BeautifulSoup(r.text, "html.parser").get_text("\n", strip=True)
            )
            if len(sub_text) > 100:
                slug = hashlib.md5(href.encode()).hexdigest()[:8]
                (CACHE_DIR / f"detail_{slug}.txt").write_text(sub_text, encoding="utf-8")
                raw_docs.append(
                    Document(
                        page_content=sub_text,
                        metadata={"source": href, "doc_id": f"scheme_{slug}"},
                    )
                )
                fetched += 1
                if fetched >= max_detail_links:
                    break
        except Exception:
            continue

    splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=140)
    chunks: list[Document] = []
    for doc in raw_docs:
        doc_id = doc.metadata.get("doc_id", "tn_doc")
        for idx, chunk in enumerate(splitter.split_documents([doc])):
            chunk.metadata["doc_id"] = doc_id
            chunk.metadata["chunk_id"] = f"{doc_id}_c{idx:03d}"
            chunk.metadata["source"] = doc.metadata.get("source", url)
            chunks.append(chunk)
    return chunks


# ---------------------------------------------------------------------------
# Step 2: Scheme Entity & Relationship Extraction
# ---------------------------------------------------------------------------
SchemeEntityType = Literal[
    "Scheme", "Department", "Eligibility", "Benefit", "Document", "TargetGroup"
]


class ExtractedEntity(BaseModel):
    name: str
    entity_type: SchemeEntityType
    description: str = ""


class EntityExtractionResult(BaseModel):
    entities: list[ExtractedEntity] = Field(default_factory=list)


class ExtractedRelationship(BaseModel):
    source: str
    relation: str
    target: str
    evidence: str = ""


class RelationshipExtractionResult(BaseModel):
    relationships: list[ExtractedRelationship] = Field(default_factory=list)


def extract_scheme_graph_data(
    chunks: list[Document],
    model_name: str = "gpt-4o-mini",
) -> tuple[list[dict], list[dict]]:
    llm = ChatOpenAI(model=model_name, temperature=0)
    entity_llm = llm.with_structured_output(EntityExtractionResult)
    rel_llm = llm.with_structured_output(RelationshipExtractionResult)

    entity_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Extract only Tamil Nadu government scheme entities explicitly present in the text. "
                "Do not fabricate schemes, amounts, or rules.",
            ),
            ("human", "Chunk {chunk_id}:\n{text}"),
        ]
    )
    rel_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Extract directed relationships using UPPER_SNAKE_CASE labels "
                "(e.g., OFFERED_BY, TARGETS, PROVIDES_BENEFIT, REQUIRES_DOCUMENT, HAS_ELIGIBILITY). "
                "Only use facts stated in the chunk.",
            ),
            ("human", "Chunk {chunk_id}\nEntities: {entities}\n\nText:\n{text}"),
        ]
    )

    canonical_nodes: dict[tuple[str, str], dict] = {}
    chunk_entities: dict[str, list[str]] = {}

    for chunk in chunks:
        cid = chunk.metadata["chunk_id"]
        res = entity_prompt.pipe(entity_llm).invoke({"chunk_id": cid, "text": chunk.page_content})
        names = []
        for e in res.entities:
            name = e.name.strip()
            if not name:
                continue
            names.append(f"{name} ({e.entity_type})")
            key = (name.lower(), e.entity_type)
            entry = canonical_nodes.setdefault(
                key,
                {
                    "name": name,
                    "entity_type": e.entity_type,
                    "description": e.description.strip(),
                    "chunk_ids": [],
                    "source": chunk.metadata.get("source", TARGET_URL),
                },
            )
            if cid not in entry["chunk_ids"]:
                entry["chunk_ids"].append(cid)
            if len(e.description.strip()) > len(entry["description"]):
                entry["description"] = e.description.strip()
        chunk_entities[cid] = names

    node_lookup = {n["name"].lower(): n["name"] for n in canonical_nodes.values()}
    seen_edges: set[tuple[str, str, str]] = set()
    relationships: list[dict] = []

    for chunk in chunks:
        cid = chunk.metadata["chunk_id"]
        known = ", ".join(chunk_entities.get(cid, [])) or "None"
        res = rel_prompt.pipe(rel_llm).invoke(
            {"chunk_id": cid, "entities": known, "text": chunk.page_content}
        )
        for r in res.relationships:
            src = node_lookup.get(r.source.strip().lower(), r.source.strip())
            tgt = node_lookup.get(r.target.strip().lower(), r.target.strip())
            rel = re.sub(r"\s+", "_", r.relation.strip().upper())
            if not src or not tgt or not rel or src.lower() == tgt.lower():
                continue
            edge_key = (src.lower(), rel, tgt.lower())
            if edge_key in seen_edges:
                continue
            seen_edges.add(edge_key)
            relationships.append(
                {
                    "source": src,
                    "relation": rel,
                    "target": tgt,
                    "evidence": r.evidence.strip(),
                    "chunk_id": cid,
                    "source_url": chunk.metadata.get("source", TARGET_URL),
                }
            )

    return list(canonical_nodes.values()), relationships


# ---------------------------------------------------------------------------
# Step 3: Dual-Write to NetworkX + Neo4j AuraDB
# ---------------------------------------------------------------------------
def _sanitize_ident(value: str, fallback: str) -> str:
    cleaned = _SAFE_LABEL_RE.sub("_", value.strip()).strip("_")
    return fallback if (not cleaned or cleaned[0].isdigit()) else cleaned


def build_networkx_graph(nodes: list[dict], relationships: list[dict]) -> nx.MultiDiGraph:
    g = nx.MultiDiGraph()
    for n in nodes:
        g.add_node(
            n["name"],
            entity_type=n["entity_type"],
            description=n["description"],
            chunk_ids=n["chunk_ids"],
            source=n["source"],
        )
    for r in relationships:
        g.add_edge(
            r["source"],
            r["target"],
            relation=r["relation"],
            evidence=r["evidence"],
            chunk_id=r["chunk_id"],
        )
    return g


def get_neo4j_graph() -> Neo4jGraph:
    uri = (os.getenv("NEO4J_URI") or "").strip()
    username = (os.getenv("NEO4J_USERNAME") or "neo4j").strip()
    password = (os.getenv("NEO4J_PASSWORD") or "").strip()
    database = (os.getenv("NEO4J_DATABASE") or "neo4j").strip()
    if not uri or not password:
        raise RuntimeError("Missing NEO4J_URI or NEO4J_PASSWORD in .env.")

    trust_mode = (os.getenv("NEO4J_TRUST_MODE") or "all").strip().lower()
    trusted = TrustSystemCAs() if trust_mode == "system" else TrustAll()
    base_uri = uri.replace("neo4j+ssc://", "neo4j://").replace("neo4j+s://", "neo4j://")
    driver_config = {"encrypted": True, "trusted_certificates": trusted}

    try:
        with GraphDatabase.driver(base_uri, auth=(username, password), **driver_config) as driver:
            driver.verify_connectivity()
    except AuthError as exc:
        raise RuntimeError(f"Neo4j auth failed for '{username}'.") from exc

    return Neo4jGraph(
        url=base_uri,
        username=username,
        password=password,
        database=database,
        driver_config=driver_config,
    )


def push_to_neo4j(nodes: list[dict], relationships: list[dict]) -> Neo4jGraph:
    neo = get_neo4j_graph()
    for n in nodes:
        label = _sanitize_ident(n["entity_type"], "Entity")
        neo.query(
            f"""
            MERGE (e:Entity {{name: $name}})
            SET e:{label},
                e.description = CASE
                    WHEN size($description) > size(coalesce(e.description, ""))
                    THEN $description ELSE e.description END,
                e.source = $source,
                e.is_canonical = true
            """,
            params={
                "name": n["name"],
                "description": n["description"],
                "source": n["source"],
            },
        )
    for r in relationships:
        rel_type = _sanitize_ident(r["relation"], "RELATED_TO")
        neo.query(
            f"""
            MERGE (src:Entity {{name: $src}})
            MERGE (tgt:Entity {{name: $tgt}})
            MERGE (src)-[rel:{rel_type}]->(tgt)
            SET rel.evidence = $evidence, rel.chunk_id = $chunk_id
            """,
            params={
                "src": r["source"],
                "tgt": r["target"],
                "evidence": r["evidence"],
                "chunk_id": r["chunk_id"],
            },
        )
    neo.refresh_schema()
    return neo


# ---------------------------------------------------------------------------
# Step 4: KG RAG Chatbot Loop (0 = NetworkX, 1 = AuraDB)
# ---------------------------------------------------------------------------
def answer_networkx(g: nx.MultiDiGraph, question: str) -> str:
    q_terms = [t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", question)]
    facts = []
    for u, v, data in g.edges(data=True):
        blob = f"{u} {v} {data.get('relation', '')} {data.get('evidence', '')}".lower()
        if not q_terms or any(t in blob for t in q_terms):
            facts.append(f"({u}) -[:{data.get('relation')}]-> ({v}) [{data.get('evidence', '')}]")
    context = "\n".join(facts[:60]) or "\n".join(
        f"({u}) -[:{d.get('relation')}]-> ({v})" for u, v, d in list(g.edges(data=True))[:40]
    )
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "Answer using ONLY the Tamil Nadu scheme graph facts. Say if missing."),
            ("human", "Facts:\n{context}\n\nQuestion: {question}"),
        ]
    )
    return prompt.pipe(llm).invoke({"context": context, "question": question}).content


def main():
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("Set OPENAI_API_KEY in .env first.")

    chunks = fetch_scheme_documents(TARGET_URL)
    print(f"Loaded {len(chunks)} chunks from {TARGET_URL}")

    nodes, relationships = extract_scheme_graph_data(chunks)
    nx_graph = build_networkx_graph(nodes, relationships)
    print(f"NetworkX synced: {nx_graph.number_of_nodes()} nodes, {nx_graph.number_of_edges()} edges")

    neo_graph: Neo4jGraph | None = None
    if os.getenv("PUSH_TO_NEO4J", "true").lower() == "true":
        try:
            neo_graph = push_to_neo4j(nodes, relationships)
            print("Neo4j AuraDB synced.")
        except Exception as exc:
            print(f"AuraDB sync skipped/failed ({exc}); NetworkX remains available.")

    active_db = "0"
    while True:
        choice = input(f"\nDB [0 = NetworkX, 1 = AuraDB, Enter = {active_db}, q = quit]: ").strip().lower()
        if choice in {"q", "quit", "exit"}:
            break
        if choice in {"0", "1"}:
            active_db = choice

        question = input("Ask a question about TN schemes: ").strip()
        if not question:
            continue
        if question.lower() in {"q", "quit", "exit"}:
            break

        if active_db == "0":
            print("\n[NetworkX]", answer_networkx(nx_graph, question))
        else:
            if neo_graph is None:
                neo_graph = get_neo4j_graph()
            chain = GraphCypherQAChain.from_llm(
                llm=ChatOpenAI(model="gpt-4o-mini", temperature=0),
                graph=neo_graph,
                verbose=True,
                allow_dangerous_requests=True,
            )
            res = chain.invoke({"query": question})
            print("\n[AuraDB]", res["result"])


if __name__ == "__main__":
    main()