# Hospital outreach and mini-CRM

A Google Colab notebook researches five Indian hospitals, ranks the leads and drafts a claims or discharge workflow proposal for each operations team. Every draft is for human review. The notebook has no mail connection.

## Run in Colab

1. Open [Google Colab](https://colab.research.google.com/) and choose **File → Upload notebook**. Select `Hospital_Outreach.ipynb`. A standard CPU runtime is sufficient.
2. Create a [Google AI Studio key](https://aistudio.google.com/apikey) on a project with billing disabled. In Colab's key icon panel, add `GEMINI_API_KEY` and enable notebook access. Alternatively enter the key at the masked prompt. Never paste it in a code cell or upload it to GitHub.
3. Choose **Runtime → Run all**. Allow several minutes for scraping and ten paced Gemini requests. The default is `gemini-3.1-flash-lite`. Check [free-tier availability](https://ai.google.dev/gemini-api/docs/pricing) and [quota](https://ai.google.dev/gemini-api/docs/rate-limits) for your project. The model ID can be changed in the first cell to a Gemini text model with structured outputs.
4. Check for **5/5 stored drafts**, current timestamps, and the expected model. Inspect the excerpts and drafts before using them. Download `results.zip` from the last cell or Colab's Files pane. It contains the CSV, draft JSON and SQLite database.
5. For a submission based on your Gemini run, replace the contents of `sample/` with the extracted results, update the sample note below and include this README and notebook in your GitHub repository or shared Drive folder. Check that the reviewer can open the link.

## Architecture

```mermaid
flowchart TD
    A[Hospital names and official URLs] --> B[HTTPX fetch and lxml text extraction]
    B --> C[Gemini structured extraction]
    C --> D[Pydantic validation and source matching]
    D --> E[Deterministic score]
    E --> F[(SQLite leads and history)]
    F --> G[Gemini outreach writer]
    G --> H{Service matches and body under 150 words?}
    H -->|Yes| I[Save draft and Day 4 reminder]
    I --> F
    H -->|Retry once then flag| J[Manual review]
    F --> K[Summary table and CSV, JSON, DB archive]
```

### Design choices

- **Collection.** HTTPX and lxml run on a CPU without a browser. The scraper reads the homepage and looks for about, service, contact and news links. It retries transient failures and skips blocked pages. If the homepage is unavailable it tries standard about and contact paths. JavaScript-only pages can yield incomplete records. Use approved public URLs and respect each site's terms.
- **Extraction.** Gemini receives bounded excerpts, marked as untrusted data. Pydantic rejects extra fields and enforces types. Exact text matching preserves a source link and nearby context for each retained fact. Missing scalars are null and missing lists are empty. Pain points are conditional questions. A literal match cannot establish whether a number describes the correct branch or whether an accreditation is current. Review these manually.
- **Scoring.** Add 25 points for a cardiac or cancer service, 20 for accreditation or at least three distinct specialties, 25 for transplant, robotic, bariatric or neurosurgical services and 30 for a public contact. Each rule fires once. Complex procedures are a proxy for documentation workload. The public contact is for research only and may be a switchboard.
- **CRM.** The official URL identifies the lead. The normal path is New → Researched → Drafted → Approved. Approval is optional and manual. A fresh successful research pass replaces an unapproved draft, preserving past versions in history. Approved records are skipped. To resume after a runtime reset, upload the saved `hospital_crm.db` into Colab's working directory before running.
- **Outreach.** A second prompt uses the stored services and hypothesis. The validator checks a shared verbatim service in subject and body, length, AI and claims or discharge language, and a nonempty follow-up. The JSON includes subject evidence. Other copy still needs human review. Follow-up is due 96 hours after drafting and should be adjusted to actual send time.
- **Data handling.** Send only public institutional information to Gemini. Do not add patient records, private contacts or credentials to the target pages or prompts. Consult Google's terms for free-tier data use.

## Included sample

The sample uses 23 public pages from Jaslok, Lilavati, Kokilaben, Sakra and Breach Candy. Codex prepared illustrative profiles and emails from these pages and supplied them as simulated Gemini responses for the local test. The notebook validated the evidence, calculated the scores and exported the records. The model field identifies these examples. The live Gemini API and Colab runtime still require verification with your own key.

| File | Review |
| --- | --- |
| `sample/hospital_crm_export.csv` | Five leads, score components, status, source URLs and excerpts |
| `sample/outreach_drafts.json` | Subjects, bodies, supporting evidence and follow-up prompts |
| `sample/hospital_crm.db` | SQLite snapshot with lead and history tables |

## Troubleshooting

For HTTP 400 or 403, check the key, API access and region. For 404, verify the model ID. For 429, check the project's remaining daily quota and retry after reset. If a site returns no usable services, replace the URL with its official department page and rerun. A retained older draft can appear after a failed refresh, so review timestamps and log messages.
