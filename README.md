# Local AI-Powered CRUD API

**Author:** Sakshi Tiwari

A REST API built with **FastAPI**, **SQLite**, **SQLAlchemy**, and a locally hosted **Ollama** (`llama3.2:1b`) model, designed to run as a **systemd** service on **WSL Ubuntu**. It provides CRUD endpoints for managing notes alongside local AI question-answering with persisted chat history — with no external AI APIs or API keys required.

## Technology Stack

- **Language:** Python 3.14
- **Web Framework:** FastAPI & Uvicorn
- **Validation:** Pydantic v2
- **Database & ORM:** SQLite (`app.db`) & SQLAlchemy 2.x
- **HTTP Client:** Requests
- **Local LLM Runtime:** Ollama
- **Model:** Llama 3.2 1B (`llama3.2:1b`)
- **Service Management:** systemd
- **Environment:** WSL Ubuntu

## Project Structure

```text
local-ai-api/
├── app/
│   ├── __init__.py      # Package marker
│   ├── ai.py            # Local Ollama HTTP client and error classes
│   ├── database.py      # SQLite engine, SessionLocal, Base, and get_db dependency
│   ├── main.py          # FastAPI app, table creation, CRUD and AI endpoints
│   ├── models.py        # SQLAlchemy ORM models (Note, ChatHistory)
│   └── schemas.py       # Pydantic v2 schemas (NoteIn, NoteUpdate, AIQuestionIn, ChatHistoryOut)
├── local-ai-api.service # systemd unit file
├── requirements.txt     # Pinned Python dependencies
├── .gitignore
└── README.md
```

> `app.db`, `venv/`, and `__pycache__/` are generated locally and excluded via `.gitignore`.

## Setup & Installation

### 1. Prerequisites

- WSL Ubuntu with Python 3 and `venv` support
- [Ollama](https://ollama.com/) installed and running locally

Verify Ollama is active and pull the `llama3.2:1b` model:

```bash
systemctl is-active ollama
ollama pull llama3.2:1b
```

### 2. Clone the Repository & Create Virtual Environment

```bash
git clone <your-repo-url>
cd local-ai-api
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Running the API

### Development (Manual Run)

From `/home/sakshi/local-ai-api` with the virtual environment active (or using `venv/bin/uvicorn`):

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- Database tables (`notes` and `chat_history`) are created automatically in `app.db` via `Base.metadata.create_all(bind=engine)` on startup.
- Interactive Swagger docs are available at `http://127.0.0.1:8000/docs`.
- OpenAPI schema is available at `http://127.0.0.1:8000/openapi.json`.

## API Endpoints

| Method | Path | Description | Request Body | Success Status | Error Statuses |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/health` | Check API health status | — | `200 OK` (`{"status": "ok"}`) | — |
| `POST` | `/notes` | Create a new note | `NoteIn` (`title`, `content`) | `201 Created` (`NoteOut`) | `422` validation error |
| `GET` | `/notes` | List all notes ordered by `id` | — | `200 OK` (`list[NoteOut]`) | — |
| `GET` | `/notes/{note_id}` | Retrieve a single note by ID | — | `200 OK` (`NoteOut`) | `404` (`Note not found`), `422` |
| `PUT` | `/notes/{note_id}` | Replace a note's `title` and `content` | `NoteIn` (`title`, `content`) | `200 OK` (`NoteOut`) | `404` (`Note not found`), `422` |
| `DELETE` | `/notes/{note_id}` | Delete a note by ID | — | `204 No Content` | `404` (`Note not found`), `422` |
| `POST` | `/ai/ask` | Ask the local Ollama model and save the Q&A | `AIQuestionIn` (`question`) | `200 OK` (`ChatHistoryOut`) | `422`, `502`, `503`, `504` |
| `GET` | `/ai/history` | List saved AI Q&A ordered newest first | — | `200 OK` (`list[ChatHistoryOut]`) | — |

### Request & Response Validation

- **`NoteIn`**: `title` (`1–200` chars, whitespace-stripped), `content` (`min_length=1`, whitespace-stripped)
- **`NoteOut`**: `id`, `title`, `content` (Pydantic v2 `ConfigDict(from_attributes=True)`)
- **`AIQuestionIn`**: `question` (`1–2000` chars, whitespace-stripped)
- **`ChatHistoryOut`**: `id`, `question`, `answer`, `created_at` (Pydantic v2 `ConfigDict(from_attributes=True)`)

### Quick `curl` Verification

```bash
curl -i http://127.0.0.1:8000/health
curl -i -X POST http://127.0.0.1:8000/notes \
  -H "Content-Type: application/json" \
  -d '{"title":"First Note","content":"Hello world"}'
curl -i http://127.0.0.1:8000/notes
curl -i -X POST http://127.0.0.1:8000/ai/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Reply with only the word: hello"}'
curl -i http://127.0.0.1:8000/ai/history
```

## How the Local AI Integration Works

1. `POST /ai/ask` validates the incoming question with `AIQuestionIn`.
2. `app/ai.py` (`ask_ollama`) sends a synchronous `POST` request via `requests` to `http://127.0.0.1:11434/api/generate` with:
   ```json
   {
     "model": "llama3.2:1b",
     "prompt": "<question>",
     "stream": false
   }
   ```
   and a timeout of `60` seconds. No network requests are made at application startup.
3. Custom exceptions map failure modes to explicit HTTP status codes without persisting failed exchanges:
   - Connection error (`OllamaUnavailableError`) → `503 Service Unavailable`
   - Request timeout (`OllamaTimeoutError`) → `504 Gateway Timeout`
   - Non-200 status, request error, invalid JSON, or empty `response` (`OllamaResponseError`) → `502 Bad Gateway`
4. On success, the trimmed answer is saved in the `chat_history` SQLite table (`id`, `question`, `answer`, `created_at`) and returned as `ChatHistoryOut`.
5. `GET /ai/history` returns saved records ordered newest first (`created_at DESC, id DESC`).

## Managing the systemd Service

The included [local-ai-api.service](local-ai-api.service) unit runs:

- **User:** `sakshi`
- **WorkingDirectory:** `/home/sakshi/local-ai-api`
- **ExecStart:** `/home/sakshi/local-ai-api/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000`
- **Type:** `simple`
- **Ordering:** `Wants=network-online.target` and `After=network-online.target`
- **Restart Policy:** `Restart=always`, `RestartSec=5`
- **Install Target:** `WantedBy=multi-user.target`

### Verify, Install, and Control

```bash
# Validate unit file syntax
systemd-analyze verify /home/sakshi/local-ai-api/local-ai-api.service

# Install and reload systemd
sudo cp /home/sakshi/local-ai-api/local-ai-api.service /etc/systemd/system/local-ai-api.service
sudo systemctl daemon-reload

# Enable on boot and start
sudo systemctl enable --now local-ai-api

# Stop / restart
sudo systemctl stop local-ai-api
sudo systemctl restart local-ai-api

# Inspect status and logs
sudo systemctl status local-ai-api
sudo journalctl -u local-ai-api -n 50 --no-pager
sudo journalctl -u local-ai-api -f
```

## Screenshots

### Ollama service and model availability

I chose `llama3.2:1b` because its approximately 1.3 GB size makes it lightweight enough to run locally on my laptop while still providing useful AI-generated responses.

Shows `ollama list` with `llama3.2:1b` available and a direct `curl` test against `http://127.0.0.1:11434/api/generate`.

![Ollama model list and generate test](screenshots/01-ollama-model.png)

### systemd service status and automatic restart

Shows `systemctl status local-ai-api` reporting `enabled` and `active (running)` after an automatic restart (PID `3666`).

![systemd service status and restart](screenshots/04-systemd-restart.png)

### FastAPI Swagger documentation

Shows the Swagger UI (`/docs`) listing all 8 endpoints for `Local AI-Powered CRUD API`.

![FastAPI Swagger documentation](screenshots/ss2.png)

### Notes CRUD endpoint testing

Verified via the `journalctl -u local-ai-api` server logs below, which show multiple successful `POST /notes` requests returning `201 Created` (as well as a `422 Unprocessable Content` validation response), followed by the `SIGKILL` exit and automatic systemd restart back to PID `3666`:

![Successful POST /notes 201 Created entries in journalctl logs](screenshots/05-journal-logs.png)

*(Direct link: [screenshots/05-journal-logs.png](screenshots/05-journal-logs.png). Note: this screenshot captures server-side log entries rather than full JSON response bodies for `GET`/`PUT`/`DELETE /notes`.)*

### Local AI question and history testing

Shows `POST /ai/ask` returning HTTP `200` with the generated answer from `llama3.2:1b` and `GET /ai/history` returning the persisted entry.

![POST /ai/ask response in Swagger UI](screenshots/03-ai-history.png)

![GET /ai/history response in Swagger UI](screenshots/03-ai-hhistory.png)

## Challenge Faced & Solution

- **Challenge:** Handling local LLM latency and failure states reliably without polluting the database or breaking existing CRUD endpoints. During testing, loading and running `llama3.2:1b` locally took several seconds (~29s across two back-to-back live calls), an unreachable Ollama server causes connection errors, and SQLite's default second-level timestamps can tie when requests happen rapidly.
- **Solution:** Built a dedicated `app/ai.py` client with `stream=False` and a 60-second timeout, separated error handling into `OllamaUnavailableError` (`503`), `OllamaTimeoutError` (`504`), and `OllamaResponseError` (`502`), deferred SQLite persistence until a valid non-empty answer is returned, and configured `ChatHistory.created_at` with microsecond-precision UTC timestamps plus deterministic ordering (`created_at DESC, id DESC`).
