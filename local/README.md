# Wardline | Local hospital outreach desk

Research Indian hospitals, prioritize leads, review evidence and approve outreach drafts. No cloud LLM, paid search API, account or notebook is required. Wardline never sends email.

## Start on Linux

Open a terminal in the folder containing this README. Run the following command.

```bash
bash start.sh
```

Open [Wardline](http://127.0.0.1:8765) in your browser. Stop it with Ctrl+C. The launcher uses installed Python packages if available or installs missing packages into .venv using uv or pip. Python 3.10+ is required. If Ollama is installed but stopped, the launcher tries to start it on loopback. When running under a different user, check that the service can see the model.

Use [Ollama](https://ollama.com/) with qwen2.5:3b. Run `ollama list` first. Only if the model is absent, run `ollama pull qwen2.5:3b`. The target workstation already has the model in the system Ollama store. Existing samples, edits and exports work even if the model is unavailable.

**Offline preview.** Open Wardline-Preview.html directly in a browser. It contains five examples and supports filters, edits, approvals and JSON export. Browser storage is separate from the server database and depends on local file permissions. Export changes before moving the file. Start the app for discovery and SQLite.

## Explore the workspace

- **Overview** ranks the current source selection, highlights the next unapproved draft and groups fit scores into high (75+), medium (50–74) and low (0–49). The due count includes every reminder whose date has passed. It does not imply the email was sent.
- **Hospitals** supports search, stage, fit threshold and sorting. Select two or three hospitals for a side-by-side comparison. Open the hospital name in the comparison to check its evidence.
- **Outreach** opens the review queue. Use the stage menu to find approved leads. The Evidence tab separates source facts from a suggested use case. Opportunity labels are service-based suggestions for discussion.
- **Follow-ups** shows an ascending schedule. Open any row to edit the proposed reminder. No messages leave the app.
- **Assistant** offers keyword and numeric filters in both versions. Try “Over 300 beds”, “High fit in Mumbai” or “Why did Fortis score 85?”. Quick search supports simple phrases. When Ollama is connected, **Ask Qwen** interprets more flexible questions into a restricted set of filters. Check the interpreted filters before relying on a result. Python applies them to saved records. The model cannot run SQL, change leads or send messages. Unknown bed counts are excluded from bed ranges.

The offline preview supports sample review, comparison, quick search and JSON download. Prior preview versions may use separate local browser storage. SQLite remains the source of truth for the running application.

## Research a city

1. Click **New research**. Choose the city and a limit of 1–10 new hospitals. Allow several minutes for CPU inference.
2. Choose hospital directories, DuckDuckGo with directory fallback, or direct links. Direct input accepts public hospital profiles on Vaidam or HexaHealth, one URL per line. The city label for direct inputs is supplied by you. See sources.json for five Mumbai links.
3. Expand the progress line to check skipped sources. A blank result can mean blocked listings, changed markup, previously saved leads or insufficient evidence. Only successfully validated leads enter the CRM. Repeated runs skip existing live URLs.
4. Select a lead. **Evidence** shows the matching service, source terms, missing facts and score. Verify the branch, recipient, accreditation and wording on the linked source. **Draft** supports editing and manual approval. Approved records must be reopened before editing. **History** shows each saved version.
5. **Follow-ups** sorts by the Day 4 reminder, 96 hours after drafting. Check the actual send date and reply status before using a reminder. All delivery and scheduling decisions stay with the reviewer.
6. Click **Export** and choose live-only CSV and JSON for submission. Exports cover the selected dataset regardless of screen filters. The all-records option includes the clearly labelled samples.

## Architecture

```mermaid
flowchart TD
  A[City or profile links] --> B[DuckDuckGo or directories]
  B --> C[HTTPX and SQLite page cache]
  C --> D[lxml facility text]
  D --> E[Local Qwen structured response]
  E --> F[Pydantic and evidence checks]
  F --> G[Fit score and outreach draft]
  G --> H[SQLite leads and event history]
  H --> I[Local review and approval]
  I --> J[CSV and draft history JSON]
```

The app binds only to 127.0.0.1. During research, city queries and public web requests leave the machine. Model prompts go only to local Ollama. The directory, search and model integrations can each fail independently. Only the two named directory domains are accepted as hospital sources. Use public institutional records only. Never paste patient information. The local database and exports are unencrypted. Keep them in a private folder.

## Component choices and efficiency

| Component | Role | Trade-off |
| --- | --- | --- |
| [HTTPX](https://www.python-httpx.org/) and [lxml](https://lxml.de/) | Reuse connections, constrain page size, parse links and remove navigation without a browser | JavaScript-only pages may not work |
| [SQLite](https://sqlite.org/) | Cache pages for 24 hours, preserve edits and prevent duplicate live URLs | Local single-user use. Expired cache entries are removed on the next successful fetch |
| [DDGS](https://github.com/deedy5/ddgs) | Optional DuckDuckGo client. The built-in HTML path works without this package | Search access may be throttled. Directory discovery is the default |
| [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) and [Pydantic](https://docs.pydantic.dev/) | One response combines extraction, discovery question and AI proposal. The model stays warm for ten minutes. One validation retry is allowed | Small models can invent facts even with a valid schema |
| [Trafilatura](https://github.com/adbar/trafilatura) | Candidate for future free-form hospital news pages | Left out of this build because directory headings and short bed labels are important here |

Optional DDGS installation uses `uv venv .venv` on a fresh setup, followed by `uv pip install --python .venv/bin/python -r requirements.txt ddgs`. Skip environment creation if .venv exists. No DDGS installation is needed for the included HTML search path.

**Grounding.** The prompt treats page text as untrusted data. Unmatched scalar facts become null. Bed counts must have adjacent bed units or a matching label. The subject and body share an exact service from the profile. The draft must mention AI and claims or discharge, include a follow-up and stay below 150 body words. The proposed workflow is a hypothesis. Source matching cannot verify the entire message, the current truth of a claim or whether a directory contact actually belongs to the hospital.

## Scoring version 2

Each hospital has three independent measures. These weights are product assumptions and have not been validated against sales outcomes. Missing evidence earns zero. Scores may underestimate facilities with sparse public listings.

| Business fit component | Weight | Evidence |
| --- | ---: | --- |
| Bed capacity | 20 | 5 for 1–49 beds, 10 for 50–99, 15 for 100–299, 20 for 300 or more |
| Clinical breadth | 20 | 5 per distinct recognized clinical term, capped at four |
| Complex care | 25 | At least one selected complex service such as transplant, cardiac catheterization, joint replacement or oncology |
| Insurance | 20 | Explicit cashless or insurer relationships. Directory menus and travel insurance do not qualify |
| Accreditation | 15 | A supported NABH, NABL or JCI mention. Check scope, especially laboratory accreditation |

**Evidence coverage** counts the populated fields out of seven. These are services, beds, accreditation, insurance, leadership, office email and dated news. This is completeness, not a probability of accuracy.

**Outreach readiness** adds 20 for services, 20 for a draft, 15 for leadership, 30 for a contact email and 15 for approval. No score implies permission to send.

**Extraction and upgrades.** Wardline combines local model output with a clinical vocabulary and source patterns. It removes common amenity text, ignores some historical or planned services and rejects off-topic drafts. Review context manually because these rules are incomplete. For generic or invalid model copy, a service-specific draft is constructed from the verified profile. On startup, upgrade.py rescans saved evidence from older records once and creates a timestamped SQLite backup in backups before changing records. Existing edits, approvals and reminder times are preserved. Automatically drafted legacy outreach is replaced using clinical workflows, with the old draft retained in history. If no service can be verified, the record remains unchanged for manual review. Stop the old process after its run finishes and restart with bash start.sh to pick up changes.

## Sample and verification

The first launch seeds five Sample records. These use selected Mumbai directory terms retrieved on 29 December 2026, with URLs and normalized evidence in sources.json. Qwen2.5 3B ran locally through llama.cpp on those terms. Its raw responses included malformed JSON and unsupported contact, leadership and news claims. The sample was normalized, filtered against the evidence and edited for specific workflows before export. It does not represent an unattended live web run. Live runs use the Ollama JSON schema, under a separate record namespace.

Run `python3 -m unittest -v` with the dependencies installed. Tests exercise the request handlers, a temporary SQLite database, cache reuse, duplicate prevention, grounding, word limits, revision conflicts, approval and export isolation. HTTP and Ollama transport tests use mocks. Run `python3 make_preview.py` to regenerate the preview and example exports from sample.json without reading your live database.

The sample files are in sample/hospital_crm_export.csv and sample/outreach_drafts.json. The working database wardline.db is created on first launch and excluded from the package. Back it up with the app stopped.
