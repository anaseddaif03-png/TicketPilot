# TicketPilot

AI consultant agent that diagnoses ERP support tickets and generates step-by-step fixes, using RAG, Mistral and Streamlit.

Built as my engineering end-of-study project (PFE), for application support teams working on the Cegid Y2 retail ERP. The interface and the generated procedures are in French.

> This public version contains no company data. Client names are placeholders, and you supply your own documents.

![Client selection screen](docs/client-selection.png)

## Features

- **Ticket analysis:** type a ticket or paste a Jira XML export, and get a diagnosis, resolution steps, warnings, a validation check and an escalation path.
- **Per-client search:** retrieved documents are filtered by client, so one client's documents are not used to answer another's ticket.
- **Many source formats:** PDF, Excel, Word, text, CSV and, optionally, video transcribed with Whisper.
- **Guarded navigation paths:** the prompt tells the model to write "À confirmer" instead of inventing an ERP menu path.
- **Follow-up chat** on each generated procedure.
- **History, statistics, and PDF or TXT export.**

## How it works

```mermaid
flowchart LR
    D[Client documents] --> I[ingest.py<br/>extract and chunk]
    I --> V[(FAISS index)]
    T[Ticket] --> R[Search filtered by client]
    V --> R
    T --> K[Mistral<br/>general Cegid Y2 knowledge]
    R --> G[Mistral<br/>procedure generation]
    K --> G
    G --> U[Streamlit interface]
    U --> S[(SQLite history)]
```

1. Documents are split into 500-word chunks with a 50-word overlap.
2. Chunks are embedded with `all-MiniLM-L6-v2` and stored in FAISS.
3. For each ticket, up to 6 chunks belonging to the selected client are retrieved.
4. Mistral writes the procedure from those chunks, plus a first answer it gives from its own general knowledge.

## Tech stack

Python, Streamlit, LangChain, FAISS, Sentence Transformers, Mistral API (`mistral-large-latest`), SQLite, Plotly

## Getting started

You need Python 3.10 or later and a [Mistral API key](https://console.mistral.ai/).

### Quick start (Windows)

Download the project, then double-click `start.bat`. It installs the libraries, asks for your Mistral key and an app password, indexes the documents and opens the app. A fictional sample document is included in `data/CLIENT_A`.

On macOS or Linux, run `python3 start.py`.

### Manual setup

```bash
git clone https://github.com/anaseddaif03-png/TicketPilot.git
cd TicketPilot
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

1. Copy `.env.example` to a new file named `.env` (never put real values in `.env.example`), then set `MISTRAL_API_KEY` and `APP_PASSWORD`.
2. Put your documents in `data/CLIENT_A`, `data/CLIENT_B` and `data/CLIENT_C`.
3. Build the index, then start the app:

```bash
python rag.py --build
streamlit run app.py
```

To rebuild one client only: `python rag.py --rebuild CLIENT_A`

## Project structure

| File | Role |
| --- | --- |
| `start.bat`, `start.py` | One-step launcher |
| `app.py` | Streamlit interface |
| `rag.py` | Index, retrieval and procedure generation |
| `ingest.py` | Document reading and chunking |
| `database.py` | Ticket history and statistics |
| `data/` | Your documents, ignored by Git except the sample |

## Limitations

- Part of each answer comes from Mistral's general knowledge of Cegid Y2, not from Cegid's documentation. The app labels it "à vérifier": check those steps before applying them.
- Ticket text and retrieved excerpts are sent to the Mistral API.
- The login is a single shared account meant for demos, not production security.

## Author

**Anas Eddaif** · [LinkedIn](https://www.linkedin.com/in/anas-eddaif-932139349/) · [GitHub](https://github.com/anaseddaif03-png)

Independent project, not affiliated with or endorsed by Cegid.
