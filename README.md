# Wardline | Hospital outreach desk

Enter an Indian city, discover hospitals, and decide which outreach drafts to approve. Each lead has a score breakdown. The reviewer can trace the clinical service in the subject back to a public profile and inspect the surrounding words. No email is sent.

![Mumbai review desk with simulated drafts](sample/preview.png)

## Run in Google Colab

1. Upload **Wardline.ipynb** to [Colab](https://colab.research.google.com/). A CPU runtime is enough. No other file is required.
2. Select a city such as Mumbai or Chennai and choose 5–10 results. **Preview** searches live directories and extracts a limited set of services, bed counts and accreditation phrases with local rules. It does not generate emails. **Gemini** enables AI extraction and drafting.
3. For Gemini, use a [Google AI Studio key](https://aistudio.google.com/apikey) from an unbilled project. Add it as a Colab secret named `GEMINI_API_KEY` with notebook access, or enter it at the hidden prompt. Leaving the prompt blank starts Preview. Check [pricing](https://ai.google.dev/gemini-api/docs/pricing) and [quotas](https://ai.google.dev/gemini-api/docs/rate-limits). The default is `gemini-3.1-flash-lite`. Model availability varies.
4. Choose **Runtime → Run all**. Allow several minutes for network requests and about two paced model requests per hospital. Review the run log, model labels, dates and number of stored drafts. Use a fresh runtime for a clean run.
5. Search the dashboard by hospital or service. Adjust minimum fit and inspect the highlighted source. In the final cell select the matching draft by name and click **Approve selected** only after review. The updated snapshot appears below that button. **Download ZIP** saves the current database, CSV, drafts JSON and offline HTML report. Colab's Files pane also contains results.zip.
6. Open Wardline.html locally for a read-only review. To continue work after a reset, upload hospital_crm.db to Colab's working directory before running. Only the active search appears in the report and CSV. SQLite retains earlier searches.

## Architecture

```mermaid
flowchart TD
 A[City and maximum results] --> B[Vaidam city listing]
 B --> C[Deduplicate and fetch public hospital profiles]
 C -->|Below target| D[HexaHealth fallback]
 D --> E[Facility text]
 C --> E
 E --> F[Gemini structured extraction]
 E -->|Preview only| G[Local pattern matching]
 F --> H[Pydantic and exact excerpt checks]
 G --> H
 H --> I[Fit score and SQLite history]
 I -->|Gemini mode| J[Draft claims and discharge proposal]
 J --> K[Check subject evidence, word limit and follow-up]
 K --> L[SQLite review queue]
 I --> L
 L --> M[Interactive dashboard and manual approval]
 M --> N[HTML, CSV, JSON and SQLite archive]
```

## Design decisions

- **Discovery.** HTTPX and lxml read public directory listings and hospital pages without a separate paid search API. The city determines the URLs. No hospital list, saved examples or local imports are needed. The crawler limits attempts, waits between profiles, retries temporary failures and skips blocked pages. It trims common navigation and review sections. Coverage depends on listing structure and availability. Check for duplicate branches and stale third-party information.
- **Grounding.** Gemini treats text as untrusted evidence. Pydantic enforces required keys, typed lists, nullable fields and no extra properties. Missing scalar facts become null. Missing lists become empty. Every retained factual string must occur in the facility excerpt. The operational hypothesis is a question. A text match alone cannot verify a current accreditation, branch identity or clinical context.
- **Fit.** Cardiac or cancer care earns 25 points, accreditation or three specialties earns 20, complex procedures earn 25, at least 300 beds earns 15, and a public contact earns 15. Each rule applies once. Missing evidence earns zero for that rule. Workload proxies help prioritize research and do not establish a hospital's problems or predict conversion.
- **Writing.** A second Gemini call reads the stored services and possible discovery question. Previous subjects discourage repetition. The draft must repeat a verified service in its subject and body, include AI and claims or discharge, stay below 150 body words, and include a follow-up. A failed content check gets one revision attempt. Review the remaining language and recipient manually.
- **History.** New → Researched → Drafted → Approved. Unapproved drafts can be replaced by successful Gemini research. Preview preserves existing drafts. Approved leads are skipped. Failed refreshes can retain earlier records. The Day 4 reminder is 96 hours after drafting, in UTC. Recheck timing after actual sending and only follow up if unanswered.
- **Privacy.** Use public institutional data only. Verify directory contacts independently. Do not enter patient data or personal records. Gemini receives public excerpts in AI mode. Keep keys out of exported files and source control.

## Sample and verification

The sample folder demonstrates five live Mumbai directory profiles with locally simulated Gemini responses written for testing. No Gemini key was available during packaging. The notebook never loads these examples. Preview discovery returned five profiles each in Mumbai and Chennai during testing. Tests covered source matching, invalid subject rejection, follow-up timing, SQLite approval, and desktop and mobile report layouts. Colab and live Gemini responses still need verification with the operator's key.

For a Gemini submission, run in a fresh Colab runtime, confirm at least five fresh profiles and five current drafts, and replace the example folder with the extracted results. Update the sample description and screenshot before sharing the notebook, README and results via GitHub or Drive.

## Troubleshooting

If fewer than five leads appear, check the listing links and try a different supported city. HTTP 400 or 403 from Gemini may indicate key or region restrictions. Check the model for 404 and available quota for 429. If embedded HTML is unavailable, open the downloaded report in a browser. Do not commit credentials.
