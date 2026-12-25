"""
build_deck.py
=============
Generates output/VyaparMitra_AI_Showcase.pptx from sample.pptx.

Rules enforced
--------------
* sample.pptx is NEVER modified — it is opened read-only via Presentation().
* Exactly 6 slides are preserved; no slides added or deleted.
* Only text content is changed; every shape's position, size, font, colour
  and style properties are inherited unchanged.
* Text is replaced by writing to existing runs wherever possible, and by
  clearing+rewriting paragraph text when run structure needs adjustment.
* Images are left untouched (no screenshots exist in the workspace).

Usage
-----
    cd "vypaar ppt"
    python build_deck.py
"""

import os
import sys
import shutil
import copy
from lxml import etree

from pptx import Presentation
from pptx.util import Pt
from pptx.dml.color import RGBColor

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
INPUT_PATH  = os.path.join(BASE_DIR, "sample.pptx")
OUTPUT_DIR  = os.path.join(BASE_DIR, "output")
OUTPUT_PATH = os.path.join(OUTPUT_DIR, "VyaparMitra_AI_Showcase.pptx")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── Soft line-break character used natively in PPTX ──────────────────────────
SOFT_BREAK = "\x0b"


# ── Helper: set all runs in a paragraph to the same text, preserving style ───
def set_para_text(para, text):
    """
    Replace the text of a paragraph by writing into existing runs.
    If there are no runs, insert a plain run so the text appears.
    Font/colour/bold/italic on run[0] is preserved; extra runs are cleared.
    """
    runs = para.runs
    if not runs:
        # Create a minimal run element if none exists
        from pptx.oxml.ns import qn
        r_elem = copy.deepcopy(para._p)
        # Just set the text directly on the paragraph XML
        for r in para._p.findall('{http://schemas.openxmlformats.org/drawingml/2006/main}r'):
            para._p.remove(r)
        new_r = etree.SubElement(
            para._p,
            '{http://schemas.openxmlformats.org/drawingml/2006/main}r'
        )
        new_t = etree.SubElement(
            new_r,
            '{http://schemas.openxmlformats.org/drawingml/2006/main}t'
        )
        new_t.text = text
        return

    # Write full text into run[0], blank out the rest
    runs[0].text = text
    for run in runs[1:]:
        run.text = ""


def set_shape_text_single_para(shape, text):
    """
    Replace all content in a text frame with a single paragraph / single run,
    preserving the first run's formatting (font, size, bold, italic, colour).
    Handles soft line breaks (\x0b) by splitting into multiple paragraphs.
    """
    tf = shape.text_frame
    if not tf.paragraphs:
        return

    segments = text.split(SOFT_BREAK)

    # For single-segment text, just edit run[0] of para[0]
    if len(segments) == 1:
        set_para_text(tf.paragraphs[0], text)
        # Blank out all other paragraphs
        for para in tf.paragraphs[1:]:
            set_para_text(para, "")
        return

    # Multi-segment: use existing paragraphs if available, else copy para[0]
    for i, seg in enumerate(segments):
        if i < len(tf.paragraphs):
            set_para_text(tf.paragraphs[i], seg)
        else:
            # Clone first paragraph XML and append
            new_p = copy.deepcopy(tf.paragraphs[0]._p)
            tf._txBody.append(new_p)
            set_para_text(tf.paragraphs[i], seg)

    # Blank remaining paragraphs beyond our segment count
    for para in tf.paragraphs[len(segments):]:
        set_para_text(para, "")


def set_shape_text_multiline(shape, lines):
    """
    Set a text frame to multiple lines (list of strings).
    Line[0] uses para[0] style (usually bold heading),
    subsequent lines use para[1] style if present (usually body).
    """
    tf = shape.text_frame
    paras = tf.paragraphs

    for i, line in enumerate(lines):
        if i < len(paras):
            set_para_text(paras[i], line)
        else:
            # Clone the last available paragraph style
            src_p = paras[-1]._p if paras else tf._txBody
            new_p = copy.deepcopy(src_p)
            tf._txBody.append(new_p)
            set_para_text(tf.paragraphs[i], line)

    # Blank remaining
    for para in tf.paragraphs[len(lines):]:
        set_para_text(para, "")


def find_shape(slide, name):
    """Return first shape matching name (exact), or None."""
    for shape in slide.shapes:
        if shape.name == name:
            return shape
    return None


# ── Slide population functions ───────────────────────────────────────────────

def build_slide1(slide):
    """
    Cover slide — LeftNote holds the three-line headline using soft line-breaks.
    The original has ONE paragraph with three \x0b-separated segments in a single
    run.  We write directly into that run to preserve formatting exactly.
    """
    left_note = find_shape(slide, "LeftNote")
    if not left_note or not left_note.has_text_frame:
        return

    tf = left_note.text_frame
    # The original has exactly one paragraph with three runs each carrying one
    # segment. We'll overwrite the whole text-frame XML cleanly.
    # Strategy: keep para[0], set run texts for three lines, nuke extra paras.
    para0 = tf.paragraphs[0]
    runs  = para0.runs

    segments = [
        "VyaparMitra AI",
        "Street Vendor Digitalization Agent",
        "PS 29  |  Edunet Hackathon \u00d7 IBM SkillsBuild on IBM Bob",
    ]

    # The original has 3 runs; write one segment per run
    for i, seg in enumerate(segments):
        if i < len(runs):
            runs[i].text = seg
        else:
            # Clone the first run's XML and append
            import copy
            new_r = copy.deepcopy(runs[0]._r)
            new_r.find(
                '{http://schemas.openxmlformats.org/drawingml/2006/main}t'
            ).text = seg
            para0._p.append(new_r)

    # Clear any extra paragraphs (para[1] onwards)
    for para in tf.paragraphs[1:]:
        set_para_text(para, "")

    print("  Slide 1: LeftNote updated")


def build_slide2(slide):
    """
    Project Introduction — team, project name, problem body,
    methodology box, conclusion box.
    """
    replacements = {
        "TextBox 2": [
            "Team : VyaparMitra Team",
            "Institute: [Your Institute Name]",
        ],
        "TextBox 5": [
            "\u201cStreet vendors are the backbone of India\u2019s informal economy\u201d",
        ],
        "TextBox 11": [
            "Project: VyaparMitra AI \u2014 PS 29 Street Vendor Digitalization Agent",
        ],
    }

    for name, lines in replacements.items():
        shape = find_shape(slide, name)
        if shape and shape.has_text_frame:
            set_shape_text_multiline(shape, lines)
            print(f"  Slide 2: {name} updated")

    # TextBox 13 — problem body (multi-paragraph)
    tb13 = find_shape(slide, "TextBox 13")
    if tb13 and tb13.has_text_frame:
        body = (
            "India has ~50 million street vendors who lack digital tools for "
            "inventory tracking, sales records, and payment safety. "
            "VyaparMitra AI bridges this gap with a voice-first, multilingual "
            "AI assistant built on a local RAG pipeline and IBM watsonx.ai \u2014 "
            "running on low-cost hardware without cloud dependency."
        )
        set_shape_text_multiline(tb13, [body])
        print("  Slide 2: TextBox 13 updated")

    # TextBox 18 — Methodology (heading + bullets)
    tb18 = find_shape(slide, "TextBox 18")
    if tb18 and tb18.has_text_frame:
        lines18 = [
            "Methodology",
            "Local RAG pipeline indexes vendor knowledge documents using keyword-based retrieval (SQLite, no dense embeddings)",
            "Flask REST API serves the AI assistant backend",
            "IBM watsonx.ai with Llama 3.3-70B-Instruct for natural-language responses",
            "Vendor inventory and sales data stored in SQLite",
            "Multilingual input (Hindi/English) preprocessed before LLM inference",
            "IBM TOOLS USED",
            "IBM Bob \u2014 workflow orchestration and development environment",
            "IBM watsonx.ai \u2014 LLM inference with Llama 3.3-70B-Instruct",
            "IBM SkillsBuild \u2014 project guidance and hackathon platform",
            "",
            ".",
        ]
        set_shape_text_multiline(tb18, lines18)
        print("  Slide 2: TextBox 18 updated")

    # TextBox 19 — Conclusion
    tb19 = find_shape(slide, "TextBox 19")
    if tb19 and tb19.has_text_frame:
        lines19 = [
            "Conclusion and Demonstration",
            "Provides street vendors with an accessible AI assistant",
            "Tracks inventory, sales records, and daily summaries",
            "Answers vendor queries in natural language (Hindi/English)",
            "Flags suspicious payment patterns for vendor safety",
            "",
            "Delivers offline-first AI for India\u2019s informal economy \u2014 no internet required",
            "",
        ]
        set_shape_text_multiline(tb19, lines19)
        print("  Slide 2: TextBox 19 updated")


def build_slide3(slide):
    """
    Development with IBM Bob — 9 step boxes.
    """
    steps = [
        ("Step1Label", "Step1Body",
         "1  PROJECT SETUP & IBM BOB WORKSPACE",
         "Initialised workspace in IBM Bob. Configured project structure with "
         "Flask app, SQLite schema, and RAG document folder."),
        ("Step2Label", "Step2Body",
         "2  KNOWLEDGE BASE CREATION",
         "Authored vendor knowledge documents (pricing guides, government schemes, "
         "payment safety tips). Indexed with local keyword-based RAG."),
        ("Step3Label", "Step3Body",
         "3  LOCAL RAG PIPELINE",
         "Built keyword-search retrieval over SQLite-stored documents. No dense "
         "embeddings or external vector DB \u2014 runs fully offline on low-cost hardware."),
        ("Step4Label", "Step4Body",
         "4  FLASK API BACKEND",
         "Developed REST endpoints for vendor queries, inventory CRUD, and sales "
         "logging. IBM Bob assisted with route scaffolding and config review."),
        ("Step5Label", "Step5Body",
         "5  IBM WATSONX.AI INTEGRATION",
         "Connected Flask backend to IBM watsonx.ai. Selected Llama 3.3-70B-Instruct "
         "for vendor-language NLU and response generation."),
        ("Step6Label", "Step6Body",
         "6  INVENTORY & SALES MODULE",
         "Implemented SQLite-backed inventory tracking and daily sales summary. "
         "Vendors add, update, and query stock via natural language."),
        ("Step7Label", "Step7Body",
         "7  MULTILINGUAL INPUT HANDLING",
         "Added text preprocessing for Hindi and English mixed input before LLM "
         "inference \u2014 enabling vendors to interact in their preferred language."),
        ("Step8Label", "Step8Body",
         "8  PAYMENT SAFETY ALERTS",
         "Built rule-based heuristics to flag unusual payment requests. IBM Bob "
         "reviewed logic for correctness and edge-case coverage."),
        ("Step9Label", "Step9Body",
         "9  END-TO-END TESTING & REVIEW",
         "Ran full workflow tests covering vendor queries, inventory ops, and "
         "payment alerts. IBM Bob verified agent config and prompt templates."),
    ]

    for label_name, body_name, label_text, body_text in steps:
        label_shape = find_shape(slide, label_name)
        body_shape  = find_shape(slide, body_name)
        if label_shape and label_shape.has_text_frame:
            set_shape_text_multiline(label_shape, [label_text])
        if body_shape and body_shape.has_text_frame:
            set_shape_text_multiline(body_shape, [body_text])
    print("  Slide 3: 9 development steps updated")


def build_slide4(slide):
    """
    IBM Bob Files & Workflow — captions updated, images left untouched.
    """
    updates = {
        "PageTitle": "IBM Bob \u2014 Files & Development Workflow",
        "LeftLabel": "IBM Bob \u2014 Project Workspace View",
        "LeftNote": (
            "[No screenshot available \u2014 IBM Bob workspace showing project files: "
            "app.py, rag_engine.py, db.py, templates/ and knowledge_docs/ folder. "
            "Agent configuration includes Flask tool bindings and watsonx.ai LLM connector.]"
        ),
        "RightLabel": "IBM Bob \u2014 Agent & Tool Configuration",
        "RightNote": (
            "[No screenshot available \u2014 IBM Bob agent config showing: watsonx.ai Llama "
            "3.3-70B-Instruct connector, SQLite tool for inventory/sales, local RAG retrieval "
            "tool bound to vendor knowledge documents, and Flask API endpoint definitions.]"
        ),
    }

    for name, text in updates.items():
        shape = find_shape(slide, name)
        if shape and shape.has_text_frame:
            set_shape_text_multiline(shape, [text])
            print(f"  Slide 4: {name} updated")


def build_slide5(slide):
    """
    Features of the Project — 5 feature boxes.
    """
    features = {
        "PageTitle":  "Features of VyaparMitra AI",
        "F1Label":    "AI ASSISTANT FOR STREET VENDORS",
        "F1Body": (
            "A conversational AI agent answers vendor queries in natural language \u2014 "
            "covering pricing, government schemes, business tips, and daily operations \u2014 "
            "via Flask API backed by IBM watsonx.ai with Llama 3.3-70B-Instruct."
        ),
        "F1Italic": (
            "Vendors interact without technical knowledge \u2014 just ask in Hindi or English."
        ),
        "F2Label": "LOCAL RAG PIPELINE",
        "F2Body": (
            "Keyword-based retrieval over indexed vendor knowledge documents stored in "
            "SQLite. Runs fully offline \u2014 no internet, no vector database, no dense "
            "embedding required."
        ),
        "F3Label": "INVENTORY & SALES TRACKING",
        "F3Body": (
            "Add, update, and query stock via natural language. Daily sales summaries "
            "are logged in SQLite and accessible through simple vendor commands."
        ),
        "F4Label": "MULTILINGUAL SUPPORT",
        "F4Body": (
            "Handles Hindi and English mixed input through text preprocessing before "
            "LLM inference \u2014 making the assistant accessible across language backgrounds."
        ),
        "F5Label": "PAYMENT SAFETY ALERTS",
        "F5Body": (
            "Rule-based heuristics flag unusual or suspicious payment requests in real "
            "time, helping vendors identify potential fraud before completing a transaction."
        ),
    }

    for name, text in features.items():
        shape = find_shape(slide, name)
        if shape and shape.has_text_frame:
            set_shape_text_multiline(shape, [text])
            print(f"  Slide 5: {name} updated")


def build_slide6(slide):
    """
    Novelty & Future Scope — 5 novelty points + 5 future scope items.
    """
    novelty = {
        "N1":     "Offline-First AI for the Informal Economy",
        "N1Body": (
            "Runs entirely on local hardware with SQLite and keyword RAG \u2014 no cloud "
            "dependency \u2014 making it viable for vendors with no reliable internet access."
        ),
        "N2":     "Vendor-Centric Knowledge Retrieval",
        "N2Body": (
            "RAG pipeline grounded in real vendor knowledge documents reduces LLM "
            "hallucination and keeps answers relevant to street-vendor realities."
        ),
        "N3":     "Natural Language Inventory Management",
        "N3Body": (
            "Vendors manage inventory and sales through plain-language commands \u2014 "
            "no app UI or technical literacy required."
        ),
        "N4":     "Multilingual Accessibility",
        "N4Body": (
            "Hindi and English mixed input is preprocessed before inference \u2014 "
            "a practical solution for India\u2019s linguistically diverse vendor population."
        ),
        "N5":     "Payment Safety Without Connectivity",
        "N5Body": (
            "Rule-based fraud detection works offline and flags suspicious transactions "
            "instantly \u2014 protecting vendors who lack digital financial literacy."
        ),
    }

    future_scope = {
        "FS1":     "01   Voice Interface (Speech-to-Text)",
        "FS1Body": (
            "Add Hindi/English voice input so vendors can interact hands-free while "
            "managing their stall \u2014 further reducing the literacy barrier."
        ),
        "FS2":     "02   IBM Granite LLM via watsonx.ai (Planned)",
        "FS2Body": (
            "Scale to full IBM Granite model inference via watsonx.ai for richer "
            "responses. Currently using Llama 3.3; Granite integration is planned, "
            "not yet deployed."
        ),
        "FS3":     "03   Mobile App with Offline Sync",
        "FS3Body": (
            "A lightweight Android app that syncs with the SQLite backend \u2014 giving "
            "vendors a simple touchscreen interface without always-on connectivity."
        ),
        "FS4":     "04   Government Scheme Auto-Matching",
        "FS4Body": (
            "Automatically match vendor profiles to eligible central/state schemes "
            "(PM SVANidhi, MUDRA) using vendor data and RAG retrieval."
        ),
        "FS5":     "05   Community Marketplace Integration",
        "FS5Body": (
            "Connect verified vendors to a local digital marketplace for bulk "
            "purchasing, peer pricing insights, and cooperative buying."
        ),
    }

    for name, text in {**novelty, **future_scope}.items():
        shape = find_shape(slide, name)
        if shape and shape.has_text_frame:
            set_shape_text_multiline(shape, [text])
            print(f"  Slide 6: {name} updated")


# ── Validation ───────────────────────────────────────────────────────────────

def validate(path):
    errors = []
    warnings = []

    prs = Presentation(path)

    # 1. Slide count
    if len(prs.slides) != 6:
        errors.append(f"Expected 6 slides, found {len(prs.slides)}")
    else:
        print(f"  [OK] Slide count: {len(prs.slides)}")

    # 2. Spot-check key shapes contain expected substrings
    checks = [
        (0, "LeftNote",    "VyaparMitra AI"),
        (1, "TextBox 11",  "VyaparMitra AI"),
        (1, "TextBox 18",  "Methodology"),
        (2, "Step1Label",  "PROJECT SETUP"),
        (2, "Step9Label",  "TESTING"),
        (3, "PageTitle",   "Files"),
        (4, "F1Label",     "AI ASSISTANT"),
        (5, "N1",          "Offline"),
        (5, "FS2",         "Granite"),
    ]

    for slide_idx, shape_name, expected in checks:
        slide  = prs.slides[slide_idx]
        shape  = find_shape(slide, shape_name)
        if shape is None:
            warnings.append(f"Slide {slide_idx+1}: shape '{shape_name}' not found")
            continue
        actual = shape.text_frame.text if shape.has_text_frame else ""
        if expected.lower() not in actual.lower():
            errors.append(
                f"Slide {slide_idx+1} '{shape_name}': "
                f"expected '{expected}' not found in '{actual[:60]}'"
            )
        else:
            print(f"  [OK] Slide {slide_idx+1} '{shape_name}' contains '{expected}'")

    # 3. Check for empty title/feature shapes
    critical_shapes = [
        (2, "Step1Label"), (2, "Step5Label"), (2, "Step9Label"),
        (4, "F1Label"), (4, "F2Label"), (4, "F3Label"),
        (5, "N1"), (5, "FS1"),
    ]
    for slide_idx, shape_name in critical_shapes:
        slide = prs.slides[slide_idx]
        shape = find_shape(slide, shape_name)
        if shape and shape.has_text_frame:
            text = shape.text_frame.text.strip()
            if not text:
                warnings.append(f"Slide {slide_idx+1} '{shape_name}' is EMPTY")

    # 4. Image check
    for slide_idx, slide in enumerate(prs.slides):
        pics = [s for s in slide.shapes if s.shape_type == 13]  # MSO_SHAPE_TYPE.PICTURE = 13
        if pics:
            print(f"  [INFO] Slide {slide_idx+1}: {len(pics)} image(s) present")

    return errors, warnings


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    if not os.path.exists(INPUT_PATH):
        print(f"[ERROR] Input file not found: {INPUT_PATH}", file=sys.stderr)
        sys.exit(1)

    print(f"Loading template: {INPUT_PATH}")
    prs = Presentation(INPUT_PATH)

    slides = prs.slides
    if len(slides) != 6:
        print(f"[WARNING] Expected 6 slides, found {len(slides)}")

    print("\nBuilding slides...")
    build_slide1(slides[0])
    build_slide2(slides[1])
    build_slide3(slides[2])
    build_slide4(slides[3])
    build_slide5(slides[4])
    build_slide6(slides[5])

    print(f"\nSaving to: {OUTPUT_PATH}")
    prs.save(OUTPUT_PATH)
    print("[OK] File saved successfully")

    print("\nRunning validation...")
    errors, warnings = validate(OUTPUT_PATH)

    if warnings:
        print("\n  Warnings:")
        for w in warnings:
            print(f"    [WARN] {w}")

    if errors:
        print("\n  Errors:")
        for e in errors:
            print(f"    [FAIL] {e}")
        sys.exit(1)
    else:
        print("\n[PASS] All validation checks passed.")

    # PDF export via LibreOffice (if available)
    lo_candidates = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "soffice",
        "libreoffice",
    ]
    lo_path = None
    for candidate in lo_candidates:
        if os.path.exists(candidate):
            lo_path = candidate
            break

    if lo_path:
        import subprocess
        pdf_out = OUTPUT_DIR
        print(f"\nExporting PDF preview via LibreOffice ({lo_path})...")
        result = subprocess.run(
            [lo_path, "--headless", "--convert-to", "pdf",
             "--outdir", pdf_out, OUTPUT_PATH],
            capture_output=True, text=True, timeout=120
        )
        if result.returncode == 0:
            print(f"[OK] PDF saved to: {pdf_out}")
        else:
            print(f"[WARN] LibreOffice export failed: {result.stderr[:200]}")
    else:
        print("\n[INFO] LibreOffice not found — skipping PDF export.")

    print(f"\n{'='*60}")
    print(f"Output file : {OUTPUT_PATH}")
    print(f"Slide count : 6")
    print(f"Status      : COMPLETE")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
