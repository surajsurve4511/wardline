# Wardline | AI hospital outreach and mini-CRM

Wardline helps a healthcare sales team decide which hospitals to contact and what to ask. It reads public hospital profiles, checks extracted services against the source, and drafts a proposal about claims or discharge workflows. A reviewer can inspect the evidence, edit the message and approve it. **Wardline never sends email.**

[Open in Google Colab](https://colab.research.google.com/github/surajsurve4511/wardline/blob/main/Wardline.ipynb) · [Notebook setup](COLAB.md) · [Local web app](local/) · [Demo walkthrough](DEMO.md)

![Wardline dashboard showing the review queue and distribution of lead scores](docs/pipeline-overview.png)

*The All records view combines live research and sample profiles. Of 15 records, nine scored at least 75 and all 15 had drafts awaiting review.*

## Review the submission

| Goal | Where to start |
| --- | --- |
| Run the assignment notebook | Open [Wardline.ipynb](Wardline.ipynb) in Colab. Set `GEMINI_API_KEY` in Secrets or use the masked prompt, then select **Runtime → Run all**. Preview mode skips AI drafting. |
| Explore the local extension without installing anything | [Download the offline preview](https://raw.githubusercontent.com/surajsurve4511/wardline/main/local/Wardline-Preview.html), save it as HTML and open it in a browser. Select **Hospitals**, then open a record and choose **Evidence**. |
| Inspect the sample outputs | [Five Mumbai profiles and scores](local/sample/hospital_crm_export.csv) · [Drafts, reminders and history](local/sample/outreach_drafts.json) · [Source terms and URLs](local/sources.json) |
| Review implementation decisions | [Web app architecture and scoring](local/README.md) · [Colab architecture and prompts](COLAB.md) |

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

## How the local app works

```mermaid
flowchart TD
    A[City search or directory URLs] --> B[HTTPX and lxml extraction]
    B --> C[Qwen structured output and clinical rules]
    C --> D[Verify facts and score the lead]
    D --> E[Validate draft or use a service-specific fallback]
    E --> F[SQLite records and history]
    F --> G[Human review and approval]
    F --> H[Day 4 reminder and exports]
```

The draft must include a verified service in both the subject and body and stay below 150 body words. Missing facts remain unknown. Day 4 is a reminder 96 hours after drafting. Reviewers must confirm that the original message was sent and remains unanswered.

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
