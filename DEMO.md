# Two-minute Wardline walkthrough

## Local web app

Use the [offline preview](local/Wardline-Preview.html) for a reproducible demonstration. Download it and open it in a browser. For live discovery, use the [local server](local/README.md) instead.

| Time | Action | What to check |
| --- | --- | --- |
| 0–20 s | Open Overview and select Samples only if running the server. | Five Mumbai records appear. |
| 20–45 s | Open Hospitals and compare Fortis Mulund with Zynova Shalby. | Compare services, beds and fit. |
| 45–75 s | Open Fortis and choose Evidence. | The source terms and points explain the 75/100 score. Missing information stays unknown. |
| 75–100 s | Read the draft and highlight the service shared by its subject and body. | The authorization question tests a hypothesis about discharge rather than asserting a problem. |
| 100–120 s | Approve the sample, open History, then check Follow-ups. | Approval records a decision. No email is sent. |

## Colab walkthrough

Prepare a complete Gemini run before recording. Keep the API key hidden. For the city switch, use a second Colab tab in Preview mode.

| Time | Show | Talking point |
| --- | --- | --- |
| 0–20 s | City and lead limit | “The only search input I need is a city. The notebook discovers the hospital names and profile URLs at runtime.” |
| 20–40 s | Run discovery for a second city | “These links come from the live directory. Coverage depends on the source, and blocked profiles are skipped.” |
| 40–65 s | Completed Gemini dashboard | “I can narrow the queue by service or fit. The score shows which signals were actually found.” |
| 65–90 s | Highlighted phrase and original source | “Here is the phrase behind this subject. I can check its context before approving. The operational question is a hypothesis.” |
| 90–110 s | Email, follow-up and approval | “The proposal addresses one workflow. Approval records my decision in SQLite. It never sends a message.” |
| 110–120 s | Download results | “The ZIP contains the audit history, leads, drafts and an interactive report that opens offline.” |

If showing the supplied example, identify the simulated drafts clearly. Use the generated Gemini report to demonstrate live AI output.
