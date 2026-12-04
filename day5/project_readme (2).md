# Sweet Crumbs Home Bakery — Agentic AI Assistant (RAG + Tools + Memory)

This repository contains a Jupyter Notebook demonstrating how to build an agentic AI assistant for **Sweet Crumbs Home Bakery** using **LangChain**, **LangGraph**, **ChromaDB**, and the **Groq API** (`openai/gpt-oss-20b`).

The notebook covers vector-based FAQ retrieval (RAG), custom `@tool` definitions, and thread-scoped conversational memory via `InMemorySaver`.

---

## 📋 Overview & Architecture

The assistant combines deterministic business logic with semantic policy lookup and persistent conversation state:

* **Vector Knowledge Base (ChromaDB):** Stores 12 core bakery policies (delivery radius/fees, UPI/cash payment rules, 12-hour cancellation policy, 48-hour photo cake lead times, allergens, storage, etc.) in an in-memory `sweet_crumbs_faq` collection.
* **Custom LangChain Tools (`@tool`):**
  * `get_price(item, qty)` — Calculates exact order totals in INR (`plum cake`: ₹500, `chocolate cake`: ₹650, `cupcake`: ₹80).
  * `is_open(day_or_time)` — Returns bakery operating hours and the 24-hour advance notice requirement.
  * `log_order(name, item, quantity, pickup_date)` — Logs confirmed customer orders once all required fields are gathered.
  * `search_faq(question)` — Queries the ChromaDB vector store (`n_results=3`) for policy and FAQ questions.
* **Thread-Level Memory (`InMemorySaver`):** Uses LangGraph's `InMemorySaver` checkpointer with `thread_id` so the agent remembers customer details (such as names and order context) across multiple turns.
* **Bilingual Guardrails:** Enforces responses under 60 words in friendly English or Telugu matching the customer, strictly grounding policy answers in `search_faq` results.

---

## 🛠️ Prerequisites & Installation

Install the notebook dependencies into the Python environment selected in VS Code:

```bash
python -m pip install chromadb langchain langchain-core langchain-groq langchain-openai langgraph python-dotenv
```

### API Key Configuration

Set `GROQ_API_KEY` in the project-root `.env` file. The notebook loads it into the Groq client:

```python
import os

from dotenv import load_dotenv
load_dotenv()
groq_api_key = os.getenv("GROQ_API_KEY")
```

*(Note: Ensure you pass the `groq_api_key` variable—not the literal string `"GROQ_API_KEY"`—to `ChatOpenAI` or `ChatGroq` to avoid `401 Invalid API Key` errors.)*

---

## 🧪 Notebook Walkthrough

### 1. ChromaDB FAQ Vector Store Setup
Initializes `chromadb.Client()`, creates the `sweet_crumbs_faq` collection, upserts 12 bakery policy documents, and tests semantic retrieval with a sample query (`"Can you send the cake to my house?"`).

### 2. LangChain Environment
Uses the packages installed in the selected Python environment; the notebook does not uninstall or modify shared packages.

### 3. LLM Initialization (`ChatGroq` & `ChatOpenAI`)
Demonstrates connecting to Groq's `openai/gpt-oss-20b` model both via `ChatGroq` and via `ChatOpenAI` pointed at Groq's OpenAI-compatible endpoint (`https://api.groq.com/openai/v1`).

### 4. Stateful Agent Creation & Invocation
Wires the four `@tool` functions into `create_agent(..., checkpointer=InMemorySaver())` and runs a test query under `thread_id="ravi"` to validate multi-tool routing and error handling.