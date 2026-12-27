# Class 12 Multimodal Knowledge Assistant

An AI-powered textbook knowledge assistant that lets Class 12 students ask natural-language questions across their uploaded study material. It uses Retrieval-Augmented Generation (RAG), automatic subject detection, PostgreSQL, and Qdrant to retrieve textbook evidence and generate source-grounded answers.

> **Project status:** Local MVP completed. The repository is intended to demonstrate the implemented application. Review the setup notes and known limitations before running it in another environment.

## Features

### Student portal
- JWT-based login with role-based access.
- Ask questions without manually selecting a subject.
- Automatic subject classification, including questions that may involve more than one subject.
- Subject-aware semantic retrieval from the Qdrant knowledge base.
- Answers generated from retrieved textbook evidence.
- Source citations with document, section/page metadata and supporting passages when available.
- Persistent conversations and message history.
- Access to personal conversations is enforced by the backend.

### Admin portal
- Admin-only dashboard.
- Upload PDF textbooks and associate them with a subject.
- File validation, size checks and SHA-256 duplicate detection.
- Synchronous document ingestion with status reporting.
- View uploaded documents and ingestion status.
- Document metadata and ingestion results displayed in the dashboard.

### Document processing and retrieval
- PDF text extraction using PyMuPDF.
- Table extraction and structured storage.
- Extraction and storage of supported embedded visual assets.
- Token-aware chunking with source metadata preservation.
- Embedding generation using `BAAI/bge-small-en-v1.5` (384 dimensions).
- Vector indexing in a single Qdrant collection: `class12_knowledge`.
- PostgreSQL records remain the authoritative source for document and chunk metadata.

## Technology stack

| Layer | Technology |
|---|---|
| Language | Python 3.11 |
| Frontend | Streamlit |
| Backend | FastAPI |
| API/data validation | Pydantic |
| ORM | SQLAlchemy 2.x |
| Relational database | PostgreSQL |
| Vector database | Qdrant (local persistent storage) |
| PDF processing | PyMuPDF |
| Embeddings | Hugging Face `BAAI/bge-small-en-v1.5` |
| Tokenization | tiktoken (`cl100k_base`) |
| LLM | Groq API (configured model) |
| Authentication | JWT |

## High-level architecture

```mermaid
flowchart TD
    A[Admin / Student] --> UI[Streamlit UI]
    UI --> API[FastAPI]
    API --> AUTH[JWT Authentication and Role Checks]
    API --> DB[(PostgreSQL)]
    API --> ING[PDF Ingestion]
    ING --> EXT[Text, Table and Supported Asset Extraction]
    EXT --> CH[Token-aware Chunking]
    CH --> EMB[Embedding Generation]
    EMB --> Q[(Qdrant: class12_knowledge)]

    UI --> ASK[Student Question]
    ASK --> CLS[Automatic Subject Classification]
    CLS --> RET[Subject-filtered Retrieval]
    RET --> Q
    RET --> EVD[Evidence and Citation Building]
    EVD --> LLM[Groq Answer Generation]
    LLM --> VAL[Citation / Grounding Validation]
    VAL --> DB
    VAL --> UI
```

## Repository structure

```text
class12_multimodal_knowledge_assistant/
├── backend/
│   ├── app/
│   │   ├── api/v1/
│   │   ├── core/
│   │   ├── crud/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── storage/
│   │   ├── documents/          # Local PDFs; excluded from Git
│   │   ├── extracted_assets/   # Local extracted assets; excluded from Git
│   │   └── qdrant/             # Local Qdrant data; excluded from Git
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── components/
│   ├── services/
│   ├── pages/
│   ├── app.py
│   └── requirements.txt
├── .gitignore
└── README.md
```

The exact set of modules may evolve as the project is extended.

## Prerequisites

- Python 3.11
- PostgreSQL
- Git
- A Groq API key
- The Python dependencies listed in `backend/requirements.txt` and `frontend/requirements.txt`

The current local setup uses a PostgreSQL database named `class12_knowledge_assistant`, schema `cka`, and a persistent local Qdrant collection named `class12_knowledge`.

## Local setup

### 1. Clone the repository

```bash
git clone https://github.com/<YOUR_GITHUB_USERNAME>/class12-multimodal-knowledge-assistant.git
cd class12-multimodal-knowledge-assistant
```

Replace `<YOUR_GITHUB_USERNAME>` with the owner of your GitHub repository.

### 2. Configure PostgreSQL

Create/configure the PostgreSQL database and schema expected by the backend:

- Database: `class12_knowledge_assistant`
- Schema: `cka`

The database tables must be initialized using the project's actual database setup scripts or migrations, if included. Do not assume that starting FastAPI automatically creates the schema.

### 3. Configure backend environment variables

Create `backend/.env` and populate it with the settings required by:

```text
backend/app/core/config.py
```

At minimum, configure the database connection, JWT signing secret, Groq API key/model settings, embedding settings, and local storage paths required by your backend configuration.

Do not commit `backend/.env` or place real credentials in this README. The root `.gitignore` excludes environment files by default while allowing example templates.

### 4. Install backend dependencies

PowerShell:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Start the API from the `backend` directory:

```powershell
python -m uvicorn app.main:app --reload
```

FastAPI Swagger documentation is available at:

```text
http://127.0.0.1:8000/docs
```

### 5. Install frontend dependencies

Open a second terminal:

```powershell
cd frontend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Start Streamlit:

```powershell
streamlit run app.py
```

The frontend API base URL is configured in `frontend/config.py`. The local default is:

```text
http://127.0.0.1:8000
```

## API overview

The backend exposes versioned REST endpoints. The implemented frontend uses these routes:

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/auth/login` | Authenticate a user and obtain a JWT |
| `GET` | `/api/v1/test/me` | Validate the token and retrieve the current user's role |
| `POST` | `/api/v1/documents/upload` | Upload and ingest a PDF (admin) |
| `GET` | `/api/v1/documents/` | List documents (admin) |
| `GET` | `/api/v1/documents/subjects` | List active subjects |
| `POST` | `/api/v1/questions/ask` | Ask a textbook question (student) |
| `GET` | `/api/v1/conversations/` | List the authenticated student's conversations |
| `GET` | `/api/v1/conversations/{conversation_id}` | Retrieve a conversation |
| `GET` | `/api/v1/messages/conversation/{conversation_id}` | Retrieve conversation messages |
| `GET` | `/api/v1/assets/{asset_id}` | Retrieve an extracted asset (student) |

See the FastAPI Swagger page for the complete request and response schemas.

## RAG configuration

The current tested configuration includes:

| Setting | Value |
|---|---|
| Embedding model | `BAAI/bge-small-en-v1.5` |
| Embedding dimensions | 384 |
| Qdrant collection | `class12_knowledge` |
| Similarity | Cosine |
| Chunk size | 450 tokens |
| Chunk overlap | 75 tokens |
| Tokenizer | `cl100k_base` |
| Retrieval top-K | 5 |
| LLM provider | Groq |

These are the project's current settings, not universal optimal values.

## Data handling and security

- JWT authentication is used for protected API requests.
- Backend dependencies enforce admin/student permissions.
- Student conversation endpoints enforce conversation ownership.
- Passwords, API keys, JWT secrets and local environment files must never be committed.
- Uploaded textbooks, extracted images/assets, local Qdrant data and local database files are excluded by `.gitignore`.
- Only publish textbook files or extracted content when you have explicit rights to redistribute them.

## Current MVP limitations

- PDF ingestion is synchronous in the current implementation; large files can take time to process.
- PDF extraction quality depends on the source PDF layout. Complex tables, scanned pages, mathematical notation, diagrams and charts may not be extracted perfectly.
- Extracted image assets are stored and can be served by the asset API. This does not imply guaranteed OCR or vision-based interpretation of every image.
- The application is configured for local development and has not been presented as a production-hardened deployment.
- RAG grounding and citation validation reduce unsupported answers but cannot guarantee that every generated answer is correct.
- The local Qdrant directory is persistent application data and is not part of the source repository.

## Before publishing

1. Confirm `.env` files, database dumps, API tokens and private keys are ignored.
2. Confirm uploaded PDFs and extracted textbook assets are not staged.
3. Review `git status` and the staged file list before committing.
4. Do not commit private user data, chat histories, or local database/vector-store files.
5. Add screenshots only after checking that they do not expose credentials, private emails or copyrighted textbook pages.
6. Report evaluation metrics only when they come from actual completed test runs.

## License

Choose and add a license before allowing reuse of this repository. If no license file is present, do not assume that the code is openly licensed for reuse.
