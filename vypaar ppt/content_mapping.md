# Content Mapping — VyaparMitra AI
## Problem Statement PS 29 — Street Vendor Digitalization Agent
### Template: sample.pptx (6 slides, 16:9, IBM Plex Sans / Arial)

---

## HOW TO READ THIS DOCUMENT

Each section maps **one slide** from `sample.pptx` to VyaparMitra AI content.
Every entry lists:
- The **shape name** (from the template analysis) that holds the original text.
- The **replacement text** to be inserted — kept within the original word-count budget.
- A **[PRESERVE]** tag for shapes that must not be changed (bars, decorative fills, images used as logos).
- A **[NO SCREENSHOT]** tag where the template expects an image but none exists in the workspace.

Font styles, colours, positions, and dimensions are **never changed** — only text content is replaced.

---

## SLIDE 1 — Project Introduction

**Template layout**: Blank (layout index 0)
**Shapes on this slide**: TopBar (AUTO_SHAPE), LeftNote (TEXT_BOX), BottomBar (AUTO_SHAPE)

| Shape Name | Action | Replacement Content |
|---|---|---|
| TopBar | **[PRESERVE]** | Coloured bar — no text, do not touch |
| BottomBar | **[PRESERVE]** | Coloured bar — no text, do not touch |
| LeftNote | **REPLACE text** | See below |

**LeftNote replacement** (font: IBM Plex Sans 40pt Bold, align CENTER, word budget ≤ 12):
```
VyaparMitra AI
Street Vendor Digitalization Agent
PS 29 — Edunet Hackathon × IBM SkillsBuild on IBM Bob
```

> **Design note**: The original text in LeftNote is the full cover headline
> ("Edunet Hackathon \n in collaboration with \n IBM SkillsBuild on IBM Bob").
> The structure (three line-break segments, same font/size/bold) is preserved.
> Only the text content changes to the project name and PS number.

---

## SLIDE 2 — Methodology and IBM Tools Used

**Template layout**: DEFAULT (layout index 5)
**Key text shapes**: TextBox 2, TextBox 5, TextBox 6, TextBox 11, TextBox 13, TextBox 18, TextBox 19

| Shape Name | Action | Replacement Content |
|---|---|---|
| TopBar / TopBar (bottom) | **[PRESERVE]** | Coloured bars |
| Picture 2, 4, 7 | **[PRESERVE]** | Team member photos — keep as-is (originals from template) |
| TextBox 2 | **REPLACE text** | `Team : VyaparMitra Team\nInstitute: [Your Institute Name]` |
| TextBox 5 (tagline) | **REPLACE text** | `"Street vendors are the backbone of India's informal economy"` |
| TextBox 6 (name, left) | **[PRESERVE]** | Keep original team member name or leave blank |
| TextBox 20 (name) | **[PRESERVE]** | Keep original team member name or leave blank |
| TextBox 6 (name, bottom) | **[PRESERVE]** | Keep original team member name or leave blank |
| TextBox 11 (project name) | **REPLACE text** | `Project: VyaparMitra AI — PS 29 Street Vendor Digitalization Agent` |
| TextBox 13 (problem body) | **REPLACE text** | See below |
| TextBox 18 (Methodology) | **REPLACE text** | See below |
| TextBox 19 (Conclusion) | **REPLACE text** | See below |

**TextBox 13 replacement** (IBM Plex Sans 16pt, word budget ≤ 40):
```
India has ~50 million street vendors who lack access to digital tools for inventory
tracking, sales records, and payment safety. VyaparMitra AI bridges this gap with
a voice-first, multilingual AI assistant built on a local RAG pipeline and IBM
watsonx.ai — running on low-cost hardware without cloud dependency.
```

**TextBox 18 replacement** (Arial 14pt, word budget ≤ 85):
```
Methodology
Local RAG pipeline indexes vendor knowledge documents using keyword-based
retrieval (no dense embedding) over SQLite
Flask REST API serves the AI assistant backend
IBM watsonx.ai with Llama 3.3-70B-Instruct for natural-language responses
Vendor data (inventory, sales, payments) stored in SQLite
Multilingual input handled via text preprocessing before LLM inference

IBM TOOLS USED
IBM Bob — workflow orchestration and development environment
IBM watsonx.ai — LLM inference with Llama 3.3-70B-Instruct
IBM SkillsBuild — project guidance and hackathon platform
```

**TextBox 19 replacement** (Arial 12pt, word budget ≤ 50):
```
Conclusion and Demonstration
Provides street vendors with an accessible AI assistant
Tracks inventory, sales records, and daily summaries
Answers vendor queries in natural language
Supports multilingual interaction (Hindi, English)
Flags suspicious payment patterns for vendor safety
```

---

## SLIDE 3 — Development with IBM Bob

**Template layout**: Blank (layout index 0)
**Structure**: 9 step-boxes (Box1–Box9), each with a Label (Step_N_Label) and Body (Step_N_Body)
**PageTitle shape**: IBM Plex Sans 24pt Bold White on TopBar

| Shape Name | Action | Replacement Content |
|---|---|---|
| TopBar, BottomBar | **[PRESERVE]** | Coloured bars |
| PageTitle | **REPLACE text** | `Development with IBM Bob` *(same as original — keep)* |
| Box1–Box9 (AUTO_SHAPE fills) | **[PRESERVE]** | Box geometry and fill colours |
| Step1Label | **REPLACE text** | `1  PROJECT SETUP & IBM BOB WORKSPACE` |
| Step1Body | **REPLACE text** | `Initialised workspace in IBM Bob. Configured project structure with Flask app, SQLite schema, and RAG document folder.` |
| Step2Label | **REPLACE text** | `2  KNOWLEDGE BASE CREATION` |
| Step2Body | **REPLACE text** | `Authored vendor knowledge documents (pricing guides, government schemes, payment safety tips). Indexed with local keyword-based RAG.` |
| Step3Label | **REPLACE text** | `3  LOCAL RAG PIPELINE` |
| Step3Body | **REPLACE text** | `Built keyword-search retrieval over SQLite-stored documents. No dense embeddings or external vector DB — runs fully offline on low-cost hardware.` |
| Step4Label | **REPLACE text** | `4  FLASK API BACKEND` |
| Step4Body | **REPLACE text** | `Developed REST endpoints for vendor queries, inventory CRUD, and sales logging. IBM Bob assisted with route scaffolding and config review.` |
| Step5Label | **REPLACE text** | `5  IBM WATSONX.AI INTEGRATION` |
| Step5Body | **REPLACE text** | `Connected Flask backend to IBM watsonx.ai. Selected Llama 3.3-70B-Instruct for vendor-language NLU and response generation.` |
| Step6Label | **REPLACE text** | `6  INVENTORY & SALES MODULE` |
| Step6Body | **REPLACE text** | `Implemented SQLite-backed inventory tracking and daily sales summary. Vendors can add, update, and query stock via natural language.` |
| Step7Label | **REPLACE text** | `7  MULTILINGUAL INPUT HANDLING` |
| Step7Body | **REPLACE text** | `Added text preprocessing for Hindi and English mixed input before LLM inference — enabling vendors to interact in their preferred language.` |
| Step8Label | **REPLACE text** | `8  PAYMENT SAFETY ALERTS` |
| Step8Body | **REPLACE text** | `Built rule-based heuristics to flag unusual payment requests. IBM Bob reviewed logic for correctness and edge-case coverage.` |
| Step9Label | **REPLACE text** | `9  END-TO-END TESTING & REVIEW` |
| Step9Body | **REPLACE text** | `Ran full workflow tests covering vendor queries, inventory ops, and payment alerts. IBM Bob verified agent config and prompt templates.` |

---

## SLIDE 4 — IBM Bob Files and Development Workflow

**Template layout**: Blank (layout index 0)
**Structure**: Two panels (LeftPanel / RightPanel) each with a label, a caption text box, and an image placeholder.

| Shape Name | Action | Replacement Content |
|---|---|---|
| TopBar, BottomBar | **[PRESERVE]** | Coloured bars |
| PageTitle | **REPLACE text** | `IBM Bob — Files & Development Workflow` |
| LeftPanel, RightPanel (box fills) | **[PRESERVE]** | Panel geometry and fill |
| LeftLabel | **REPLACE text** | `IBM Bob — Project Workspace View` |
| LeftNote | **REPLACE text** | `[No screenshot available — IBM Bob workspace showing project files: app.py, rag_engine.py, db.py, templates/, and knowledge_docs/ folder structure]` |
| RightLabel | **REPLACE text** | `IBM Bob — Agent & Tool Configuration` |
| RightNote | **REPLACE text** | `[No screenshot available — IBM Bob agent configuration showing Flask tool bindings, watsonx.ai LLM connector, SQLite tool, and RAG retrieval tool wired to the VyaparMitra AI agent]` |
| Picture 2 (left image) | **[NO SCREENSHOT]** | No project screenshot exists in workspace — original template image is preserved as placeholder |
| Picture 4 (right image) | **[NO SCREENSHOT]** | No project screenshot exists in workspace — original template image is preserved as placeholder |

> **Important**: Since no actual project screenshots exist in the workspace, the
> original template images are left in place. The caption text boxes are updated
> to describe what the screenshots *would* show. This is clearly distinguished
> from fabricated content — the captions are honest placeholders.

---

## SLIDE 5 — Features of the Project

**Template layout**: Blank (layout index 0)
**Structure**: One wide left feature block (Box1) + four smaller right blocks (Box2–Box5)
**Note**: Template has 5 feature slots; we map 5 core features and merge related ones.

| Shape Name | Action | Replacement Content |
|---|---|---|
| TopBar, BottomBar | **[PRESERVE]** | Coloured bars |
| PageTitle | **REPLACE text** | `Features of VyaparMitra AI` |
| Box1–Box5 (fills) | **[PRESERVE]** | Box geometry and fill colours |
| F1Label | **REPLACE text** | `AI ASSISTANT FOR STREET VENDORS` |
| F1Body | **REPLACE text** | `A conversational AI agent answers vendor queries in natural language — covering pricing, government schemes, business tips, and daily operations — via Flask API backed by IBM watsonx.ai with Llama 3.3-70B-Instruct.` |
| F1Italic | **REPLACE text** | `Vendors interact without any technical knowledge — just ask in Hindi or English.` |
| F2Label | **REPLACE text** | `LOCAL RAG PIPELINE` |
| F2Body | **REPLACE text** | `Keyword-based retrieval over indexed vendor knowledge documents stored in SQLite. Runs fully offline — no internet, no vector database, no dense embedding required.` |
| F3Label | **REPLACE text** | `INVENTORY & SALES TRACKING` |
| F3Body | **REPLACE text** | `Add, update, and query stock via natural language. Daily sales summaries are logged in SQLite and accessible through simple vendor commands.` |
| F4Label | **REPLACE text** | `MULTILINGUAL SUPPORT` |
| F4Body | **REPLACE text** | `Handles Hindi and English mixed input through text preprocessing before LLM inference — making the assistant accessible to vendors across language backgrounds.` |
| F5Label | **REPLACE text** | `PAYMENT SAFETY ALERTS` |
| F5Body | **REPLACE text** | `Rule-based heuristics flag unusual or suspicious payment requests in real time, helping vendors identify potential fraud before completing a transaction.` |

---

## SLIDE 6 — Novelty and Future Scope

**Template layout**: Blank (layout index 0)
**Structure**: Left panel (Novelty — 5 point pairs N1/N1Body … N5/N5Body) + Right panel (Future Scope — 5 items FS1/FS1Body … FS5/FS5Body)

| Shape Name | Action | Replacement Content |
|---|---|---|
| TopBar, BottomBar | **[PRESERVE]** | Coloured bars |
| PageTitle | **REPLACE text** | `Novelty & Future Scope` *(same as original — keep)* |
| NoveltyBox, ScopeBox (fills) | **[PRESERVE]** | Panel fills |
| NoveltyHeader | **REPLACE text** | `NOVELTY & UNIQUENESS` *(same — keep)* |
| N1 | **REPLACE text** | `Offline-First AI for the Informal Economy` |
| N1Body | **REPLACE text** | `Runs entirely on local hardware with SQLite and keyword RAG — no cloud dependency — making it viable for vendors with no reliable internet access.` |
| N2 | **REPLACE text** | `Vendor-Centric Knowledge Retrieval` |
| N2Body | **REPLACE text** | `RAG pipeline grounded in real vendor knowledge documents reduces LLM hallucination and keeps answers relevant to street-vendor realities.` |
| N3 | **REPLACE text** | `Natural Language Inventory Management` |
| N3Body | **REPLACE text** | `Vendors manage inventory and sales through plain-language commands — no app UI or technical literacy required.` |
| N4 | **REPLACE text** | `Multilingual Accessibility` |
| N4Body | **REPLACE text** | `Hindi and English mixed input is preprocessed before inference — a practical solution for India's linguistically diverse vendor population.` |
| N5 | **REPLACE text** | `Payment Safety Without Connectivity` |
| N5Body | **REPLACE text** | `Rule-based fraud detection works offline and flags suspicious transactions instantly — protecting vendors who lack digital financial literacy.` |
| ScopeHeader | **REPLACE text** | `FUTURE SCOPE` *(same — keep)* |
| FS1 | **REPLACE text** | `01   Voice Interface (Speech-to-Text)` |
| FS1Body | **REPLACE text** | `Add Hindi/English voice input so vendors can interact hands-free while managing their stall — further reducing the literacy barrier.` |
| FS2 | **REPLACE text** | `02   IBM Granite LLM via watsonx.ai (Full Deployment)` |
| FS2Body | **REPLACE text** | `Scale to full IBM Granite model inference via watsonx.ai for richer, more context-aware responses. Currently using Llama 3.3; Granite integration is planned, not yet deployed.` |
| FS3 | **REPLACE text** | `03   Mobile App with Offline Sync` |
| FS3Body | **REPLACE text** | `A lightweight Android app that syncs with the SQLite backend — giving vendors a simple touchscreen interface without requiring always-on connectivity.` |
| FS4 | **REPLACE text** | `04   Government Scheme Auto-Matching` |
| FS4Body | **REPLACE text** | `Automatically match vendor profiles to eligible central and state government schemes (PM SVANidhi, MUDRA) using vendor-provided data and RAG retrieval.` |
| FS5 | **REPLACE text** | `05   Community Marketplace Integration` |
| FS5Body | **REPLACE text** | `Connect verified vendors to a local digital marketplace for bulk purchasing, peer pricing insights, and cooperative buying to reduce procurement costs.` |

---

## GLOBAL NOTES FOR build_deck.py

1. **Never** call `prs.save('sample.pptx')` — output path is `output/VyaparMitra_AI_Showcase.pptx`.
2. All shape replacements use `run.text = ...` or `para.text = ...` on the **existing** runs — never delete and re-add shapes.
3. Font names, font sizes, bold/italic flags, and colour objects on each run are **not changed**.
4. Slide 1 LeftNote: use `\x0b` (vertical tab = soft line break in PPTX) between segments, matching the original.
5. Slide 4 images: leave `Picture 2` and `Picture 4` untouched on both slides (2 and 4) since no replacement screenshots exist.
6. Slide 2 team member photos (Picture 2, 4, 7) and name text boxes: leave untouched.
7. Word-count budgets are soft limits — stay within 20% of originals to avoid overflow.
