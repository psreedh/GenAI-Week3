# Tamil Nadu Government Schemes — Knowledge Graph RAG

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![Neo4j](https://img.shields.io/badge/Neo4j-AuraDB-008CC1?logo=neo4j&logoColor=white)
![NetworkX](https://img.shields.io/badge/NetworkX-MultiDiGraph-orange)
![LangChain](https://img.shields.io/badge/LangChain-KG--RAG-1C3C3C)
![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini-412991?logo=openai&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

A dual-backend **Knowledge Graph Retrieval-Augmented Generation (KG-RAG)** pipeline built in Python. It scrapes Tamil Nadu government scheme pages, extracts structured entities and relationships using **OpenAI (`gpt-4o-mini`)**, writes the graph simultaneously to **NetworkX** (in-memory) and **Neo4j AuraDB**, and provides an interactive CLI chatbot to query either backend.

## Features

* **Automated Web Scraping & Caching**: Fetches scheme listings, HTML tables, and linked detail pages from `tn.gov.in` with automatic local caching (`tn_scheme_cache/`) as a fallback if live fetching fails.
* **Structured LLM Extraction**: Uses LangChain + Pydantic structured outputs (`gpt-4o-mini`) to extract domain-specific entities and directed relationships without hallucinating facts.
* **Dual-Write Graph Storage**:
  * **NetworkX (`MultiDiGraph`)**: Fast, local, in-memory graph for zero-dependency querying.
  * **Neo4j AuraDB**: Persistent cloud graph database using `MERGE` queries to avoid duplicates and preserve canonical node descriptions.
* **Interactive Hybrid QA CLI**: Switch seamlessly between NetworkX context-retrieval QA (`0`) and Neo4j `GraphCypherQAChain` (`1`) during the same chat session.

## Graph Schema & Visualization

The pipeline maps unstructured government scheme text into a structured knowledge graph with the following schema:

```mermaid
graph LR
    S[Scheme] -->|OFFERED_BY| D[Department]
    S -->|TARGETS| T[TargetGroup]
    S -->|PROVIDES_BENEFIT| B[Benefit]
    S -->|REQUIRES_DOCUMENT| DOC[Document]
    S -->|HAS_ELIGIBILITY| E[Eligibility]
```

## Architecture Pipeline

1. **Fetch & Chunk (`fetch_scheme_documents`)**
   * Scrapes the target URL, parses HTML tables and text, follows up to `20` internal scheme detail links, and splits content using `RecursiveCharacterTextSplitter` (`chunk_size=900`, `chunk_overlap=140`).
2. **Entity & Relationship Extraction (`extract_scheme_graph_data`)**
   * Extracts canonical **Entities**: `Scheme`, `Department`, `Eligibility`, `Benefit`, `Document`, `TargetGroup`.
   * Extracts directed **Relationships** in `UPPER_SNAKE_CASE` (e.g., `OFFERED_BY`, `TARGETS`, `PROVIDES_BENEFIT`, `REQUIRES_DOCUMENT`, `HAS_ELIGIBILITY`) with supporting evidence.
3. **Graph Sync (`build_networkx_graph` & `push_to_neo4j`)**
   * Builds an in-memory `nx.MultiDiGraph`.
   * Optionally syncs nodes and relationships to Neo4j AuraDB and refreshes the graph schema.
4. **Interactive Chatbot Loop (`main`)**
   * **Mode `0` (NetworkX)**: Matches question terms against graph edges/evidence and answers strictly from retrieved facts.
   * **Mode `1` (Neo4j AuraDB)**: Uses `GraphCypherQAChain` to translate natural language questions into Cypher queries and execute them against AuraDB.

## Prerequisites

* **Python** 3.10+
* **OpenAI API Key**
* **Neo4j AuraDB** instance (optional if using NetworkX only)

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/<your-username>/<your-repo-name>.git
   cd <your-repo-name>
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

## Configuration (`.env`)

Create a `.env` file in the root directory:

```env
# Required
OPENAI_API_KEY=your_openai_api_key_here

# Neo4j AuraDB (Required if PUSH_TO_NEO4J=true)
PUSH_TO_NEO4J=true
NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_neo4j_password_here
NEO4J_DATABASE=neo4j

# Optional: Certificate trust mode ('all' or 'system')
NEO4J_TRUST_MODE=all

# Optional: Set to false if tn.gov.in raises SSL verification errors
VERIFY_SSL=true
```

## Usage

Run the script:

```bash
python your_script_name.py
```

### Interactive CLI Commands

Once the graph is built and synced, you will see the prompt:

```text
DB [0 = NetworkX, 1 = AuraDB, Enter = 0, q = quit]:
```

* Type **`0`** to query the local **NetworkX** graph.
* Type **`1`** to query **Neo4j AuraDB** via Cypher generation.
* Press **`Enter`** to keep using the currently active backend.
* Type **`q`**, **`quit`**, or **`exit`** to close the chatbot.

### Example Questions

* *"Which department offers the listed schemes?"*
* *"What documents are required for eligibility?"*
* *"Which target groups receive benefits from these schemes?"*

## Offline / Fallback Caching

If the live request to `https://www.tn.gov.in/scheme_list.php?dep_id=Mg==` fails due to network or SSL issues:

1. The script automatically checks for `tn_scheme_cache/scheme_list.html`.
2. You can manually save the webpage HTML to `tn_scheme_cache/scheme_list.html` and re-run the script.
3. If AuraDB sync fails or is skipped, the script continues running with **NetworkX** available.

## Security Note

The Neo4j query chain uses `allow_dangerous_requests=True` inside `GraphCypherQAChain` to permit LLM-generated Cypher execution. Only run this against trusted prompts and consider using read-only Neo4j database credentials in production environments.

## License

This project is open-source and available under the [MIT License](LICENSE).