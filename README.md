# Automated Customer Support Ticket Classification and Routing System

An end-to-end NLP and workflow automation prototype for a customer service desk. It classifies incoming text, estimates priority and sentiment, suggests a department and queues tickets for human approval, stores the ticket in SQLite, and provides draft responses for human review.

## Architecture

```mermaid
flowchart LR
    A[Dashboard or n8n webhook] --> B[FastAPI]
    B --> C[NLP classifier]
    C --> D[Priority and routing rules]
    D --> E[(SQLite)]
    E --> F[Support desk queue]
    F --> G[Human-reviewed response]
```

## Features

- Multinomial Naive Bayes using word and bigram features, with a manual-review default and optional experimental automatic routing.
- Eleven support categories including payment, account, refund, shipping and invoice.
- Rule-based urgency and sentiment, with a security escalation override.
- Ticket history, status transitions, department metrics and searchable API documentation.
- Template responses by default; optional local Ollama draft generation, never automatic email sending.
- Importable n8n webhook workflow and automated tests.

## Quick start

Python 3.11+ recommended. Run commands from the repository root in separate terminals as indicated.

```shell
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt httpx
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

In a second terminal, activate the same environment:

```shell
python -m streamlit run dashboard.py
```

Open the dashboard at http://localhost:8501 and API documentation at http://127.0.0.1:8000/docs. The app runs with the included 66 original synthetic demo examples, without downloading a model or setting an API key.

## Train on the public dataset

The [Bitext Customer Support LLM Chatbot Training Dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) contains 26,872 generated, linguist-curated customer-service question/answer pairs. It is not a log of real customer interactions. The dataset card lists CDLA-Sharing-1.0; review the terms before redistributing. The external CSV is not included in this repository.

```shell
python scripts/download_data.py
python train.py --data data/bitext.csv
```

Training removes normalized duplicate inputs, excludes conflicting labels, uses a seeded stratified 80/20 holdout, reports accuracy, macro-F1, per-category precision/recall/F1 and confusion matrix, then saves a final model trained on all retained examples. Restart the API to load the saved model. Artifacts remain local in `artifacts/`.

### Verified evaluation

| Evaluation | Examples | Accuracy | Macro F1 |
|---|---:|---:|---:|
| Bitext random holdout | 4,853 | 99.42% | 99.47% |
| Bitext token-signature grouped holdout | 4,880 | 99.49% | 99.45% |
| Independent synthetic tickets | 110 | 48.18% | 46.72% |

The random split training accuracy was 99.67%. Similar training/holdout performance does not show a classic large overfitting gap, but the independent test reveals poor transfer to different language. Token-signature grouping removes word-order duplicates, not all semantic paraphrases. The 110 independent examples are original, synthetic, balanced across the 11 labels, and have no exact normalized overlap with the source corpus (not real customer logs). The model was frozen before this test. Neither result is a production accuracy guarantee.

At scores of 0.55 or higher, independent accuracy was only 53.06% (89.09% coverage). The model score is uncalibrated. **The default is therefore a manual-triage queue**, with a suggested department; staff confirm or change the assignment. Critical security tickets escalate to Security Review. Set TICKET_AUTO_ROUTE=1 only for controlled experimentation; do not use it for live routing without further validation.

Reproduce the tests:
```shell
python scripts/evaluate_split.py
python scripts/evaluate_independent.py
```

See [split metrics](reports/split_evaluation.json) and [independent metrics](reports/independent_evaluation.json). The 66-example demo fixture is a smoke-test dataset only.

## Sample request

```json
{"subject": "Unauthorized charge", "message": "My account was hacked and I see a charge I did not authorize."}
```

Submit as POST /tickets. The security rule assigns Critical priority and Security Review regardless of classifier category. Dashboard users can inspect and update the ticket; no refund or outbound email is performed.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Service/model status |
| POST | /tickets | Classify, route, persist |
| GET | /tickets | List/filter tickets |
| GET | /tickets/{id} | Retrieve a ticket |
| PATCH | /tickets/{id}/status | Change status |
| PATCH | /tickets/{id}/department | Confirm or change department |
| POST | /tickets/{id}/draft | Generate optional draft |
| GET | /stats | Queue metrics |

## n8n integration

Import `n8n/ticket-intake.json` into n8n. Start the API and adjust the HTTP Request URL if n8n runs in Docker or on another host (host.docker.internal is commonly used on Docker Desktop). The workflow receives a POST webhook with subject and message, calls the API and returns the categorized ticket. Use the test webhook URL in n8n during development. It is intentionally inactive until configured. Live n8n execution has not been verified in this environment.

## Optional local LLM

Install and start Ollama and pull a model of your choice. Set `OLLAMA_MODEL` to the installed model name before starting the API, for example in PowerShell:

```powershell
$env:OLLAMA_MODEL = "llama3.2"
```

The dashboard's Generate suggested reply button requests a draft from the local Ollama server. Without a configured model, or if the server fails, it returns the template. Never send a generated response without human review. The LLM integration requires your local model and has not been exercised live here.

## Tests

```shell
python -m unittest discover -s tests -v
```

Core tests require only Python. FastAPI integration tests require the dependencies and httpx. The test workflow is configured for GitHub Actions.

## Prototype limitations

- English only, small demo classifier, heuristic sentiment and urgency; not a production accuracy claim.
- No authentication, encryption, access control, retry deduplication or audit trail yet. Keep the API and webhook local, use synthetic tickets only and never paste secrets or actual customer data into the demo.
- Human review is required before communication; the LLM has no action tools.
- SQLite suits a local prototype; production deployment requires secure identity, retention controls and monitoring.
