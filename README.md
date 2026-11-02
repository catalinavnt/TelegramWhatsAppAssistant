
# Telegram/WhatsApp AI Business Assistant

A portfolio project demonstrating a multilingual business assistant for Telegram/WhatsApp, powered by local language models and Retrieval-Augmented Generation (RAG).

The assistant answers questions from company documents, collects sales leads, and supports human-agent handoff. Incoming Telegram updates are stored in a persistent queue before processing.

The project includes a fictional company knowledge base for testing and demonstrations.

## Features

- Telegram integration through an authenticated webhook.
- Multilingual responses: Romanian, English, Spanish, French, German, and Italian.
- RAG over company documents stored in SQLite and indexed in Chroma.
- Document chunking with boundary-aware splitting and overlap.
- Lead extraction and qualification.
- Validation of extracted lead fields before saving.
- Limited follow-up attempts for missing lead information.
- Human-agent handoff and conversation resumption.
- Persistent update queue with duplicate detection.
- Recovery of interrupted processing after worker restarts.
- Separate handling of rejected sends and uncertain message delivery.
- Per-chat rate limits and queue capacity limits.
- API-key protection for administrative endpoints.
- Docker Compose deployment.

## Architecture

```mermaid
flowchart LR
    Telegram -->|Webhook| ngrok
    ngrok --> API[FastAPI]
    API --> SQLite[(SQLite)]
    API --> Chroma[(Chroma)]
    API --> Ollama

    Worker -->|Read queued updates| SQLite
    Worker --> Ollama
    Worker --> Chroma
    Worker -->|Send response| Telegram
```

Docker Compose runs three services:

| Service | Responsibility |
|---|---|
| `api` | Webhook ingestion, document management, and administrative endpoints |
| `worker` | Message processing, response generation, and Telegram delivery |
| `chroma` | Vector storage and similarity search |

Ollama and ngrok run on the Windows host in the current development setup.

The API and worker share a SQLite volume. Chroma uses a separate persistent volume.

## Technology Stack

- Python 3.12
- FastAPI and Uvicorn
- SQLAlchemy and SQLite
- Ollama
- Chroma
- Lingua language detector
- HTTPX
- Docker Compose
- Python unittest

Configured models:

- Chat: `qwen3:8b`
- Embeddings: `qwen3-embedding:0.6b`

## Project Structure

```text
app/
├── data/
│   └── knowledge_demo.json
├── database/
├── rag/
├── schemas/
├── services/
├── main.py
├── telegram_worker.py
├── seed_knowledge.py
└── index_demo_knowledge.py

tests/
Dockerfile
compose.yaml
.dockerignore
.env.example
.gitignore
requirements.txt
README.md
```

## Requirements

- Docker Desktop running Linux containers
- Python 3.12 for local scripts and tests
- Ollama installed on the host
- A Telegram bot token from BotFather
- ngrok or another public HTTPS endpoint for webhook delivery

Containers must be able to reach Ollama at:

```text
http://host.docker.internal:11434
```

## Getting Started

### 1. Clone the repository

```powershell
git clone https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
cd YOUR_REPOSITORY
```

### 2. Create the local Python environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Create `.env` from the example file:

```powershell
Copy-Item .env.example .env
```

Configure the following values:

```dotenv
# Ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3:8b
OLLAMA_EMBEDDING_MODEL=qwen3-embedding:0.6b

# Chroma
CHROMA_VERSION=1.5.9
CHROMA_DB_PATH=./chroma_db
CHROMA_COLLECTION_NAME=knowledge_demo_v1

# Local SQLite configuration
DATABASE_URL=sqlite:///./assistant.db

# Administrative access
ADMIN_API_KEY=

# Telegram
TELEGRAM_BOT_TOKEN=
TELEGRAM_WEBHOOK_SECRET=
TELEGRAM_WEBHOOK_URL=https://YOUR_PUBLIC_HOST/telegram/webhook
```

Generate separate random values for `ADMIN_API_KEY` and
`TELEGRAM_WEBHOOK_SECRET`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 4. Download the Ollama models

```powershell
ollama pull qwen3:8b
ollama pull qwen3-embedding:0.6b
```

Keep Ollama running.

### 5. Start the public tunnel

In a separate terminal:

```powershell
ngrok http 8000
```

Set `TELEGRAM_WEBHOOK_URL` in `.env` using the HTTPS forwarding address,
followed by `/telegram/webhook`.

Keep ngrok running while testing webhook delivery.

### 6. Start Docker services

Stop any API or worker instances running directly on Windows, then run:

```powershell
docker compose build api
docker compose up -d
docker compose ps
```

Open the API documentation:

```text
http://localhost:8000/docs
```

### 7. Register the Telegram webhook

In Swagger UI:

1. Click **Authorize** and enter `ADMIN_API_KEY`.
2. Execute `POST /telegram/set-webhook`.
3. Confirm that Telegram reports success.

If the public tunnel URL changes, update `.env`, recreate the application
containers, and register the webhook again:

```powershell
docker compose up -d --force-recreate api worker
```

## Demo Knowledge Base

The demo uses **NexaFlow Studio**, a fictional company offering chatbots,
websites, and business automations.

All company details, prices, delivery estimates, contact information, and
policies are fictional portfolio data.

The knowledge base covers:

- Company overview
- Available services
- Demonstration pricing
- Delivery estimates
- Sales and quotation process
- Contact and support

### Load the source documents

With the API running, execute from the local Python environment:

```powershell
python -m app.seed_knowledge
```

The script creates the demo documents through the API. Repeated runs skip
matching documents and reject conflicting content.

### Generate chunks and embeddings

```powershell
docker compose stop worker
python -m app.index_demo_knowledge
docker compose up -d worker
```

The indexing pipeline is:

```text
SQLite documents → text chunks → Ollama embeddings → Chroma
```

Inspect the active collection:

```powershell
docker compose exec api python -c "from app.rag.chroma_service import collection; print('Collection:', collection.name); print('Chunks:', collection.count())"
```

### Example Questions

| User message | Expected behavior |
|---|---|
| How much does a standard chatbot cost? | Answers using the pricing information in the knowledge base |
| I need a chatbot for my business. | Collects project requirements and contact details |
| Can I speak with a human? | Registers the handoff request and pauses automated replies |
| Where is your office located? | Explains that the information is unavailable instead of inventing an address |

Model outputs are probabilistic; these examples are evaluation scenarios,
not guaranteed responses.

## Message Processing

The webhook validates and stores an update before acknowledging receipt.

```text
pending → processing → ready → sending → done
```

Additional outcomes:

- `failed`: processing attempts were exhausted or sending was rejected.
- `delivery_unknown`: message delivery could not be confirmed.

Duplicate updates are identified by Telegram's `update_id`.

Interrupted generation can be retried after restart. Interrupted or
uncertain sends are not automatically repeated, because the message may
already have reached Telegram.

## Resource Limits

Current defaults:

| Limit | Value |
|---|---:|
| Accepted messages per chat within 60 seconds | 5 |
| Active updates per chat | 3 |
| Active updates across the queue | 100 |
| Processing attempts per update | 3 |

Active updates have one of these statuses:

```text
pending, processing, ready, sending
```

Messages exceeding a chat limit are acknowledged and discarded.
Global queue capacity and temporary database failures return HTTP `503`,
allowing Telegram to retry delivery.

These limits apply to the Telegram ingestion path.

## Administrative API

Administrative requests use:

```text
X-API-Key: YOUR_ADMIN_API_KEY
```

Key endpoints include:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/knowledge` | List source documents |
| POST | `/knowledge` | Create a source document |
| POST | `/knowledge/{document_id}/index` | Index a document |
| GET | `/leads` | List extracted leads |
| GET | `/conversations/{phone}` | Read the latest conversation for a contact |
| POST | `/conversations/{conversation_id}/resume` | Resume automated replies |
| POST | `/conversations/{conversation_id}/reset` | Mark a conversation closed |
| POST | `/telegram/set-webhook` | Register the Telegram webhook |

For Telegram contacts, the `phone` parameter contains the Telegram chat ID.

## Tests

Run from the repository root with the virtual environment active:

```powershell
python -m unittest discover -s tests -v
```

Tests cover areas including:

- Telegram response validation and network failures
- Duplicate update handling
- Queue limits
- Worker delivery states
- Lead-data validation
- Text chunking

The covered HTTP failure scenarios use mocked responses, and queue tests
use temporary in-memory SQLite databases.

## Useful Docker Commands

```powershell
# Check service status
docker compose ps

# Follow worker logs
docker compose logs -f worker

# Inspect API logs
docker compose logs --tail 100 api

# Rebuild and recreate application containers
docker compose build api
docker compose up -d --force-recreate api worker

# Stop services and preserve named volumes
docker compose down

# Start services again
docker compose up -d
```

Avoid `docker compose down -v` unless you intend to delete the named
volumes and their stored data.

## Security and Scope

- Secrets are loaded at runtime and excluded from the Docker build context.
- Administrative endpoints require an API key.
- Telegram webhook requests require the configured secret header.
- Only private Telegram text messages are accepted.
- The application image runs as a non-root user.
- Chroma is not published to the host.
- Extracted lead values are checked against permitted fields, types, and lengths.
- Business-scope prompts and intent classification guide the assistant's behavior.
