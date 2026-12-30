<div align="center">

# BidPilot
### Make every bid count.

**Evidence-first tender preparation agent for small businesses.**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Fly Sprites](https://img.shields.io/badge/Runtime-Fly%20Sprites-6552A6?style=flat-square)
![Connector](https://img.shields.io/badge/Connector-GitHub-181717?style=flat-square&logo=github)
![Status](https://img.shields.io/badge/Status-Prototype-388E3C?style=flat-square)
![Hack-mas](https://img.shields.io/badge/Hack--mas-2026-red?style=flat-square)

Built by **Debangan Roy** for Fly.io Hack-mas 2026.

[Live private workspace](https://bidpilot-catrs.sprites.app/) · [Hack-mas](https://fly.io/hackmas/) · [Try the example](examples/)

</div>

---

## Why BidPilot?

A small supplier finds a promising tender, but must manually compare pages of requirements against company evidence. Missing a document, overlooking an expiry, or mistaking a turnover requirement can cost a business an opportunity. BidPilot turns documents into a traceable review queue and a draft bid pack. It does not promise qualification or automatic submission.

## What the agent does

| Stage | Actual capability |
| --- | --- |
| Observe | Reads one searchable tender PDF and supporting evidence from local uploads or a connected repository folder. |
| Interpret | Extracts requirement candidates with source page references. Optional free-model extraction requires a separate active model connector. |
| Evaluate | Matches candidate evidence, identifies missing documents, flags possible turnover shortfalls and expired evidence. |
| Plan | Builds a prioritized action queue; distinguishes missing evidence, owner decisions and unresolved questions. |
| Act | Generates a review-ready ZIP with the checklist, action queue and explicitly selected supporting evidence. |
| Remember | Persists owner review decisions across restarts and invalidates affected decisions when evidence changes. |

> **Important:** candidate matches are not certification. Check the original tender and every amendment, exact fiscal years, applicability, authenticity and all deadlines before submitting.

## Architecture

```mermaid
flowchart LR
  A[Owner workspace] --> B[BidPilot agent]
  C[GitHub folder] --> D[Sprites gateway]
  E[Box folder optional] --> D
  D --> B
  B --> F[Document extraction]
  F --> G[Evidence matching and checks]
  G --> H[Review queue]
  H --> I[Owner decisions]
  I --> J[Draft bid pack]
  I --> K[Persistent workspace]
  K --> G
```

- **Fly Sprite:** persistent Linux runtime, private HTTPS service, on-demand wake.
- **GitHub connector:** real authenticated GitHub API calls through the Sprite gateway; API credentials stay off the Sprite.
- **Box connector:** implemented adapter, not activated for this deployment.
- **Model integration:** optional OpenRouter free-route adapter; no connected LLM in the current deployment. The default agent uses deterministic evidence analysis, and works without paid APIs.
- **Backend:** Python 3, Poppler, bounded local file parsing, atomic private JSON state with process locking.
- **UI:** responsive browser interface, vanilla JavaScript, original CSS, no external runtime packages.

## Quick start

Python 3.11+ and Poppler (`pdftotext`):

```sh
python3 server.py serve
# http://127.0.0.1:8080
python3 -m unittest discover -s tests -v
```

### Connected example

1. Create a Sprite and approve its GitHub connector in the Fly dashboard.
2. In BidPilot, choose **GitHub (dedicated folder)**.
3. Input `deba12-tech/BidPilot/examples` and select **Sync folder**.
4. Review the extracted clauses and the deliberately below-threshold turnover figure.
5. Save a review decision and download the draft pack.

All bundled tender and evidence examples are **fictional training files**, not real credentials or actual bids. For evaluating extraction against an authentic public document, the [Supreme Court public tender PDF](https://cdnbbsr.s3waas.gov.in/s3ec0490f1f4972d133619a60c30f3559e/uploads/2026/12/2026121095.pdf) may be downloaded separately. Never submit fictional evidence. Do not place confidential company documents in a public repository.

## Deploy on Fly Sprites

1. Create one Sprite on the Free plan (verify credit and do not enable paid billing).
2. Upload this repository's code into the Sprite; install Python and `poppler-utils` if needed.
3. Keep the Sprite URL private. Register the HTTP service on port 8080 running `python3 /home/sprite/bidpilot/server.py serve --host 0.0.0.0`.
4. In the Fly dashboard, connect GitHub and grant the selected Sprite only the access required. Use the selected dedicated folder.
5. Optionally configure a Sprite exec automation for `python3 /home/sprite/bidpilot/server.py watch` at a chosen interval after checking compute budget. It never submits bids, sends messages or contacts authorities. The scheduled recheck is not enabled by default.

[Sprites quickstart](https://docs.fly.io/sprites/quickstart) · [Connectors](https://docs.fly.io/sprites/sprites-2/connectors) · [Automations](https://docs.fly.io/sprites/sprites-2/automations)

## Verification and limitations

- Actual prototype deployed on a private Fly Sprite. Authenticated health endpoint verified.
- Live GitHub gateway connection verified. The Box and optional model connectors have not been activated.
- Core automated tests cover extraction, evidence invalidation, review-pack handling, file validation and connector failure. The public PDF test is optional when that source file is available locally.
- OCR for image-only PDFs, full regulatory equivalence, eligibility certification, bid submission and financial payment are outside scope. Extraction is limited to the first 80 PDF pages; always verify full documentation and corrigenda.
- Documents are retained in the private workspace for repeat review; delete workspace when finished. Provider checkpoints/backups may retain copies. No third-party model receives content unless the owner explicitly enables it. This prototype is not professionally penetration-tested.

## Roadmap

- Additional evidence types and document-format validation.
- Consent-based local OCR and richer entity/date checks.
- Optional, budget-capped model integration and reminders.
- Multi-tenant workspace security and independently validated procurement workflows.

---

**BidPilot** is an independent preparation tool; it is not affiliated with any procurement authority and does not issue official decisions.
