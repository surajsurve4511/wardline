# Wardline | Hospital outreach and mini-CRM

Wardline helps a healthcare sales team find hospitals, verify clinical services and prepare a claims or discharge proposal. The local web app uses Qwen 2.5 3B through Ollama and stores review history in SQLite. No messages are sent.

## Run the web app

From the repository root, run the following commands.

```bash
cd local
bash start.sh
```

Open [Wardline on localhost](http://127.0.0.1:8765). The app includes five labelled Mumbai examples. For fresh research, start Ollama with `qwen2.5:3b` installed and select **New research**. Public web discovery requires internet access. Inference stays on the machine.

- [Setup, architecture, scoring and tests](local/README.md)
- [Offline preview](local/Wardline-Preview.html) — download the HTML file and open it in a browser.
- [Sample CRM export](local/sample/hospital_crm_export.csv) and [drafts with history](local/sample/outreach_drafts.json)

## Workflow

```mermaid
flowchart TD
    A[City or profile URLs] --> B[Directory search and HTML extraction]
    B --> C[Qwen and clinical terminology matching]
    C --> D[Validate evidence and calculate fit]
    D --> E[SQLite CRM and draft history]
    E --> F[Review and approve outreach]
    F --> G[Day 4 reminders and exports]
```

Check the evidence for each proposed service. Fit measures business relevance, coverage shows which fields were found, and readiness reflects available contact and review information. Missing public information is not proof that a hospital lacks a service.

## Original Colab workflow

The [notebook](Wardline.ipynb), [original instructions](COLAB.md), [walkthrough](DEMO.md) and [earlier samples](sample/) are retained separately. The local app runs independently of Colab.
