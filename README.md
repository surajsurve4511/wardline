# Wardline | AI hospital outreach and mini-CRM

Wardline helps a healthcare sales team decide which hospitals to contact and what to ask. It reads public hospital profiles, checks extracted services against the source, and drafts a proposal about claims or discharge workflows. A reviewer can inspect the evidence, edit the message and approve it. **Wardline never sends email.**

[Open in Google Colab](https://colab.research.google.com/github/surajsurve4511/wardline/blob/main/Wardline.ipynb) · [Notebook setup](COLAB.md) · [Local web app](local/) · [Architecture](#architecture-and-tech-stack) · [Demo walkthrough](DEMO.md)

![Wardline dashboard showing the review queue and distribution of lead scores](docs/pipeline-overview.png)

*The All records view combines live research and sample profiles. Of 15 records, nine scored at least 75 and all 15 had drafts awaiting review.*

## Review the submission

| Goal | Where to start |
| --- | --- |
| Run the assignment notebook | Open [Wardline.ipynb](Wardline.ipynb) in Colab. Set `GEMINI_API_KEY` in Secrets or use the masked prompt, then select **Runtime → Run all**. Preview mode skips AI drafting. |
| Explore the local extension without installing anything | [Download the offline preview](https://raw.githubusercontent.com/surajsurve4511/wardline/main/local/Wardline-Preview.html), save it as HTML and open it in a browser. Select **Hospitals**, then open a record and choose **Evidence**. |
| Inspect the sample outputs | [Five Mumbai profiles and scores](local/sample/hospital_crm_export.csv) · [Drafts, reminders and history](local/sample/outreach_drafts.json) · [Source terms and URLs](local/sources.json) |
| Review implementation decisions | [Web app architecture and scoring](local/README.md) · [Colab architecture and prompts](COLAB.md) |

## Architecture and tech stack

Wardline has two runnable implementations. The [Colab notebook](Wardline.ipynb) uses Gemini for structured extraction and a second request for drafting. The [local application](local/) uses Qwen 2.5 3B through Ollama. It requests facts and proposed wording together to reduce model calls on a CPU. Python checks the evidence, calculates the scores and controls what gets saved.

### Local application

```mermaid
flowchart TD
    UI[HTML, CSS and JavaScript] -->|Start research| API[Python WSGI server]
    API --> JOB[Background research thread]
    JOB --> FETCH[HTTPX and lxml]
    FETCH <-->|Cache for 24 hours| CACHE[(SQLite page cache)]
    FETCH -->|Public requests| WEB[Vaidam and HexaHealth]
    FETCH --> TEXT[Clean facility text]
    TEXT --> RULES[Clinical vocabulary and patterns]
    TEXT --> LLM[Ollama with Qwen 2.5 3B]
    LLM --> SCHEMA[Pydantic Analysis]
    SCHEMA --> VERIFY[Check claims against source text]
    RULES --> VERIFY
    VERIFY --> FIT[Score lead and validate draft]
    FIT -->|Valid draft| DB[(SQLite leads and events)]
    FIT -->|Generic or invalid wording| FALLBACK[Service-specific draft]
    FALLBACK -->|Validate again| DB
    API <-->|Review, edit and approve| DB
    API -->|Progress and results| UI
    DB --> EXPORT[CSV and JSON exports]
```

| Component | Technology | Engineering decision |
| --- | --- | --- |
| [Review desk](local/static/desk.js) | HTML, CSS, vanilla JavaScript | The browser polls the research job and lets reviewers compare hospitals, inspect evidence and edit drafts. |
| [API and job control](local/app.py) | Python 3.10+, `wsgiref`, `threading` | A worker handles research while the server continues serving the dashboard on `127.0.0.1:8765`. One research job runs at a time. |
| [Discovery and scraping](local/discovery.py) | HTTPX, lxml, optional DDGS | City search, DuckDuckGo or direct links lead to allowed directory profiles. Request spacing, bounded retries and a 24-hour cache reduce repeat traffic. |
| [Extraction](local/engine.py) | Ollama, Qwen 2.5 3B, Pydantic | The [prompt](local/prompt.py) treats web text as untrusted. A strict JSON schema specifies the expected fields and allows missing facts. |
| [Evidence and scoring](local/intelligence.py) | Python regular expressions and clinical terminology | Rules exclude amenities, recover facts missed by the model and calculate [fit, coverage and readiness](local/README.md#scoring-version-2) separately. |
| [CRM](local/store.py) | SQLite, Python CSV and JSON libraries | A unique source identity prevents repeat imports. A transaction saves each edit with its history event. A revision check rejects stale edits from another tab. |
| [Optional assistant](local/assistant.py) | Qwen and a Pydantic filter schema | The model proposes search filters. Python applies them to saved records. Quick search also works without inference. |

### How one hospital becomes a draft

1. **Collect evidence.** A research request starts a background job. It skips known profile URLs, reads the page and removes navigation and unrelated content.
2. **Check the model output.** Schema validation checks the response structure. A separate pass checks the text for clinical terms and supporting evidence. A page with no verified service is skipped after one validation retry.
3. **Choose the wording.** The subject and body must share a verified service. The body must stay under 150 words and mention AI and claims or discharge. If the proposed wording fails these checks or is too generic, the app builds a service-specific draft, validates it again and labels its origin.
4. **Record the decision.** SQLite stores the source, score breakdown, draft and event history. The Day 4 reminder is set 96 hours after drafting. Approval records a human decision. Reviewers must confirm delivery and check for replies before following up.

**Data boundary.** Public search and directory requests use the internet. The local app sends model prompts to Ollama on `127.0.0.1:11434`. In Gemini mode, the notebook sends selected public excerpts to Gemini. Both workflows are intended for public institutional information only.

## From a hospital profile to an outreach draft

### 1. Compare hospital records

The directory distinguishes live records from samples. Filter by stage or score, then compare up to three hospitals. Each row shows how much evidence was available alongside the business fit score.

![Hospital directory with source labels, evidence coverage, opportunities and lead scores](docs/hospital-directory.png)

### 2. Check the evidence before outreach

Global Hospital & Research Institute Pune scored **95/100 for business fit** but only **40/100 for outreach readiness**. Four of seven evidence fields were populated (57%), and the office email was still unverified. The reviewer needs to confirm a recipient before using the draft.

![Global Hospital profile with a cardiology draft, missing email warning and Day 4 reminder](docs/draft-review.png)

The 74-word draft uses service-specific rules. It asks how the team handles a change from a diagnostic procedure to an intervention. The Day 4 reminder is saved for review. The optional Ask Qwen feature did not return a response during this demonstration.

## A finding from the Pune run

![Wardline showing seven Pune hospital drafts while Qwen processes the eighth profile](docs/pune-research.png)

*Local research in progress on 29 December 2026. Seven drafts were saved while Qwen processed the eighth profile. The screenshot shows the original scoring rules.*

Ruby Hall Clinic scored **15/100** in this run. The directory listed 750 beds, cardiac catheterization labs and accreditation, but the model selected a restaurant from the amenities list as a clinical service. The phrase appeared on the page, so exact text matching alone failed to catch the error.

The updated local app filters amenity text, checks clinical terminology and recovers structured fields from the source. It separates business fit, evidence coverage and outreach readiness. Reprocessing the saved profile produced **75/100** under the [revised rules](local/README.md#scoring-version-2).

| Ruby Hall evidence | Fit points |
| --- | ---: |
| 750 beds | 20 |
| Three recognized clinical terms | 15 |
| Complex care, including cardiac catheterization | 25 |
| Accreditation mentions | 15 |
| No qualifying insurance evidence in the excerpt | 0 |
| **Total** | **75** |

Both the extraction and the weights changed. The score prioritizes review. It does not measure conversion probability or establish a hospital's operational problems.

## Run locally on Linux

```bash
git clone https://github.com/surajsurve4511/wardline.git
cd wardline/local
bash start.sh
```

Open [Wardline on localhost](http://127.0.0.1:8765). For fresh research, install [Ollama](https://ollama.com/), run `ollama pull qwen2.5:3b` if needed, then choose **New research**. Public discovery uses the internet. The local app runs inference on your machine.

## Verification and sample provenance

- **Local app** — Nine automated tests cover source validation, score boundaries, caching, CRM history, approval conflicts, filtering, exports and database upgrades. Run `python3 -m unittest -v` from `local/` with the dependencies installed. Network and model transport tests use mocks.
- **Mumbai examples** — The [local examples](local/sample/) use selected public source terms, local Qwen extraction and manually reviewed drafts. They are separate from the Pune screenshot.
- **Colab** — The [notebook examples](sample/) use simulated Gemini responses. A live end-to-end Gemini run in Colab remains unverified. The notebook and local extension use different scoring rules.
