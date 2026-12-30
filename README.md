
# Telegram AI Business Assistant

[![Tests](https://github.com/catalinavnt/TelegramWhatsAppAssistant/actions/workflows/tests.yml/badge.svg)](https://github.com/catalinavnt/TelegramWhatsAppAssistant/actions/workflows/tests.yml)

This Telegram assistant answers questions from company documents, collects sales leads, and lets a human operator take over a chat. FastAPI accepts messages and stores them in SQLite. A separate worker retrieves relevant information from Chroma, prepares replies, and sends them to Telegram.

**You can integrate any AI provider that supports the tasks you need**, including cloud APIs such as OpenAI, Anthropic, or Google Gemini and self-hosted models. The demo uses Ollama locally. [See how to connect another provider](#using-another-ai-provider).

**Try the demo:** [Set up the bot](#getting-started), [index the demo documents](#demo-knowledge-base), then [test a conversation](#demo-walkthrough). The sample business, NexaFlow Studio, is fictional.

Telegram is the primary integration. The experimental WhatsApp webhook is disabled by default.

## Demo walkthrough

The demo documents are in Romanian. Try these messages in English to check cross-language retrieval and lead qualification in the same chat.

| Send in Telegram | What to check |
|---|---|
| I need a chatbot for my business. | The assistant asks for a missing project detail. |
| How much does a standard chatbot cost? | It uses the [demo pricing document](app/data/knowledge_demo.json) to give an indicative range of €900–€1,800 for one channel, even with an incomplete lead. |
| My budget is €1,500. I need it ready next month. | Check the budget and timeline in `GET /leads`. |
| I'd like to speak to a human. | The assistant acknowledges the request and pauses automated replies. |
| I also need it to work on Telegram. | The message appears in the conversation history for the operator. |

Use the [administrative API](#administrative-api) to send an operator reply and resume automation. Then ask **Do you offer maintenance?** The demo document lists optional maintenance starting at €80 per month.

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

## Using another AI provider

You can choose chat and embedding models independently. For example, you can generate replies through a hosted API while keeping document embeddings local.

The current implementation calls Ollama's HTTP API directly. For a provider with a different API, adapt the authentication, request format, and response parsing in the relevant services:

- **Chat and classification:** adapt the `/api/chat` calls in [the chat services](app/services/) and [RAG answer generation](app/rag/rag_service.py). Preserve the JSON output expected by the intent classifier and lead extractor.
- **Document and query embeddings:** adapt the `/api/embed` call in [the embedding service](app/rag/embedding_service.py). If you switch embedding models, use a fresh Chroma collection and reindex the documents so searches use the same model as the index.

The setup instructions below use the local Ollama configuration.

## Architecture

```mermaid
flowchart LR
    Telegram -->|Webhook| ngrok
    ngrok --> API[FastAPI]
    API --> SQLite[(SQLite)]
    API -->|Index documents| Chroma[(Chroma)]
    API -->|Generate embeddings| Ollama

    Worker -->|Read updates and save replies| SQLite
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

Default demo models:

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

.github/workflows/tests.yml
scripts/evaluate_intents.py
tests/
Dockerfile
compose.yaml
.dockerignore
.env.example
.gitignore
requirements.txt
README.md
```

## Requirements for the local demo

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
git clone https://github.com/catalinavnt/TelegramWhatsAppAssistant.git
cd TelegramWhatsAppAssistant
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

Set `CHROMA_VERSION` to the installed client version. Compose uses it for both the Python client in the application image and the Chroma server. You can check the version in the active virtual environment:

```powershell
python -c "from importlib.metadata import version; print(version('chromadb'))"
```

The following example uses Chroma 1.5.9. Replace the version placeholder in `.env` and use the same collection name for indexing and retrieval.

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

# Experimental integration
WHATSAPP_ENABLED=false
```

Generate separate random values for `ADMIN_API_KEY` and
`TELEGRAM_WEBHOOK_SECRET`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32)); print(secrets.token_urlsafe(32))"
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

The Telegram webhook validates each private text message and stores accepted updates before acknowledging receipt. The worker reads the conversation, releases the database transaction, and runs model inference. This lets the webhook queue messages from other chats while Ollama is busy.

Before saving a reply, the worker checks whether the conversation or lead changed during inference. If it did, the worker prepares a fresh reply once. The conversation changes and the prepared reply are committed together.

```text
pending → processing → ready → sending → done
```

While a human operator is handling the chat, the worker records incoming messages and moves each update directly from `processing` to `done`.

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
| POST | `/conversations/{conversation_id}/reset` | Close the conversation so the next message starts a new history |
| POST | `/telegram/conversations/{conversation_id}/messages` | Send an operator reply to a Telegram chat awaiting handoff |
| POST | `/telegram/set-webhook` | Register the Telegram webhook |

### Operator handoff

1. In [Swagger UI](http://localhost:8000/docs), click **Authorize** and enter the value of `ADMIN_API_KEY`.
2. Call `GET /conversations/{phone}` with the Telegram chat ID from the incoming update (`message.chat.id`). Copy the returned `conversation_id`. The `contact_id` in `GET /leads` is an internal database ID.
3. While the conversation is `waiting_for_human`, call `POST /telegram/conversations/{conversation_id}/messages` with a body such as `{"message": "Hi, this is Alex. I can help with your project."}`.
4. Call `POST /conversations/{conversation_id}/resume` to enable automated replies for subsequent messages.

Reset closes the current conversation. The next message starts a new conversation with an empty message history. Lead details belong to the contact and persist across resets.

## Tests

[GitHub Actions](.github/workflows/tests.yml) runs the unit tests on pushes and pull requests using Python 3.12. To run the same suite locally, open a separate PowerShell terminal in the repository root with the virtual environment active:

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
$env:DATABASE_URL = "sqlite:///:memory:"
$env:CHROMA_DB_PATH = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
$env:CHROMA_HOST = ""
$env:WHATSAPP_ENABLED = "false"
python -m unittest discover -s tests -v
```

Tests cover areas including:

- Telegram response validation and network failures
- Duplicate update handling
- Queue limits
- Worker delivery states
- Lead-data validation
- Text chunking
- Enqueuing a second chat while the worker waits for a simulated model response
- Knowledge questions during lead qualification and conversation history after reset
- Intent parsing and fallback for unexpected model output

The concurrency test uses a temporary SQLite file and separate connections. Model calls and Telegram delivery are simulated in the unit suite.

### Evaluate intent classification with Ollama

With Ollama running, use a fresh terminal with the virtual environment active:

```powershell
python -m scripts.evaluate_intents
```

The script compares the configured model's predictions with expected labels for individual English messages. Each example starts with an empty history. Use the [demo walkthrough](#demo-walkthrough) to check how earlier messages affect classification.

## WhatsApp integration

With `WHATSAPP_ENABLED=false` or unset, FastAPI omits both WhatsApp routes from Swagger. `GET /webhook` and `POST /webhook` return HTTP 404. Telegram uses `POST /telegram/webhook`.

The experimental WhatsApp handler processes messages synchronously and lacks POST signature verification and message deduplication. Keep it disabled for the public demo. After changing the flag in `.env`, recreate the API container with `docker compose up -d --force-recreate api`.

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
