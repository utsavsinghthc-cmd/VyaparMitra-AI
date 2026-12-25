"""
inspect_template.py
-------------------
Reads sample.pptx (read-only) and writes template_analysis.txt.
Requires: pip install python-pptx
"""

import os
import sys
from pptx import Presentation
from pptx.util import Emu
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor

PPTX_PATH = os.path.join(os.path.dirname(__file__), "sample.pptx")
OUT_PATH  = os.path.join(os.path.dirname(__file__), "template_analysis.txt")

ALIGN_NAMES = {
    PP_ALIGN.LEFT:      "LEFT",
    PP_ALIGN.CENTER:    "CENTER",
    PP_ALIGN.RIGHT:     "RIGHT",
    PP_ALIGN.JUSTIFY:   "JUSTIFY",
    PP_ALIGN.DISTRIBUTE:"DISTRIBUTE",
    None:               "INHERIT",
}

SHAPE_TYPE_NAMES = {
    MSO_SHAPE_TYPE.AUTO_SHAPE:   "AUTO_SHAPE",
    MSO_SHAPE_TYPE.PICTURE:      "PICTURE",
    MSO_SHAPE_TYPE.GROUP:        "GROUP",
    MSO_SHAPE_TYPE.TEXT_BOX:     "TEXT_BOX",
    MSO_SHAPE_TYPE.PLACEHOLDER:  "PLACEHOLDER",
    MSO_SHAPE_TYPE.TABLE:        "TABLE",
    MSO_SHAPE_TYPE.CHART:        "CHART",
    MSO_SHAPE_TYPE.LINE:         "LINE",
    MSO_SHAPE_TYPE.FREEFORM:     "FREEFORM",
    MSO_SHAPE_TYPE.MEDIA:        "MEDIA",
}

def emu_to_cm(emu):
    return round(emu / 360000, 2)

def emu_to_pt(emu):
    return round(emu / 12700, 1)

def color_str(color_obj):
    try:
        if color_obj and color_obj.type is not None:
            rgb = color_obj.rgb
            return f"#{rgb}"
    except Exception:
        pass
    return "NONE/INHERITED"

def shape_type_name(shape):
    try:
        return SHAPE_TYPE_NAMES.get(shape.shape_type, f"OTHER({shape.shape_type})")
    except Exception:
        return "UNKNOWN"

def extract_text_info(shape):
    lines = []
    if not shape.has_text_frame:
        return lines
    tf = shape.text_frame
    full_text = tf.text.strip()
    word_count = len(full_text.split()) if full_text else 0
    lines.append(f"      Word count : {word_count}")
    lines.append(f"      Word wrap  : {tf.word_wrap}")
    for pi, para in enumerate(tf.paragraphs):
        pf = para._pPr if para._p is not None else None
        align = ALIGN_NAMES.get(para.alignment, str(para.alignment))
        para_text = para.text.strip()
        lines.append(f"      Para[{pi}] align={align}  text={repr(para_text[:80])}")
        for ri, run in enumerate(para.runs):
            font = run.font
            fname = font.name or "INHERITED"
            fsize = emu_to_pt(font.size) if font.size else "INHERITED"
            bold  = font.bold
            italic = font.italic
            fcolor = color_str(font.color)
            rtext = run.text[:60]
            lines.append(
                f"        Run[{ri}] font={fname}  size={fsize}pt  "
                f"bold={bold}  italic={italic}  color={fcolor}  "
                f"text={repr(rtext)}"
            )
    return lines

def slide_bg_color(slide):
    try:
        bg = slide.background
        fill = bg.fill
        if fill.type is not None:
            if fill.type.name == "SOLID":
                return f"SOLID #{fill.fore_color.rgb}"
            return fill.type.name
    except Exception:
        pass
    return "NONE/THEME"

def main():
    prs = Presentation(PPTX_PATH)

    width_emu  = prs.slide_width
    height_emu = prs.slide_height
    width_cm   = emu_to_cm(width_emu)
    height_cm  = emu_to_cm(height_emu)
    ratio      = round(width_emu / height_emu, 4)

    out_lines = []
    sep = "=" * 72

    out_lines.append(sep)
    out_lines.append("  TEMPLATE ANALYSIS — sample.pptx")
    out_lines.append(sep)
    out_lines.append(f"  Total slides     : {len(prs.slides)}")
    out_lines.append(f"  Slide width      : {width_cm} cm  ({width_emu} EMU)")
    out_lines.append(f"  Slide height     : {height_cm} cm  ({height_emu} EMU)")
    out_lines.append(f"  Aspect ratio     : {ratio}  (~{round(ratio, 2)}:1)")
    out_lines.append("")

    # Slide layouts available
    out_lines.append("  AVAILABLE SLIDE LAYOUTS:")
    for i, layout in enumerate(prs.slide_layouts):
        out_lines.append(f"    [{i}] {layout.name}")
    out_lines.append("")

    for slide_idx, slide in enumerate(prs.slides):
        layout_name = slide.slide_layout.name
        layout_idx  = list(prs.slide_layouts).index(slide.slide_layout) \
                      if slide.slide_layout in list(prs.slide_layouts) else "N/A"

        out_lines.append(sep)
        out_lines.append(f"  SLIDE {slide_idx + 1}  |  Layout index={layout_idx}  name='{layout_name}'")
        out_lines.append(sep)
        out_lines.append(f"  Background: {slide_bg_color(slide)}")
        out_lines.append(f"  Shape count: {len(slide.shapes)}")
        out_lines.append("")

        for sh_idx, shape in enumerate(slide.shapes):
            stype = shape_type_name(shape)
            left  = emu_to_cm(shape.left)   if shape.left   is not None else "?"
            top   = emu_to_cm(shape.top)    if shape.top    is not None else "?"
            w     = emu_to_cm(shape.width)  if shape.width  is not None else "?"
            h     = emu_to_cm(shape.height) if shape.height is not None else "?"

            out_lines.append(f"  Shape[{sh_idx}] name='{shape.name}'")
            out_lines.append(f"    type        : {stype}")
            out_lines.append(f"    position    : left={left}cm  top={top}cm")
            out_lines.append(f"    dimensions  : w={w}cm  h={h}cm")

            if shape.has_text_frame:
                raw_text = shape.text_frame.text.strip()
                out_lines.append(f"    text        : {repr(raw_text[:200])}")
                out_lines += extract_text_info(shape)

            elif stype == "PICTURE":
                out_lines.append(f"    image name  : {shape.name}")

            elif stype == "GROUP":
                out_lines.append(f"    group shapes: {len(shape.shapes)}")

            elif stype == "TABLE":
                tbl = shape.table
                out_lines.append(f"    table size  : {tbl.rows.__len__()} rows x {len(tbl.columns)} cols")

            out_lines.append("")

    # Slide-by-slide replacement summary
    out_lines.append(sep)
    out_lines.append("  SLIDE-BY-SLIDE REPLACEMENT GUIDE")
    out_lines.append(sep)
    replacement_guide = [
        ("Slide 1", "Title, subtitle, tagline text boxes are replaceable. "
                    "Background gradient/image and logo shapes should be preserved. "
                    "Replace: project name, one-liner description, team/institute line."),
        ("Slide 2", "Section header and bullet-list placeholders are replaceable. "
                    "Replace: methodology list, tools used. Keep layout icons/graphics."),
        ("Slide 3", "Numbered list or step-box shapes are replaceable. "
                    "Replace: 9 development stage labels. Keep shape geometry and colours."),
        ("Slide 4", "Image placeholder(s) and caption text boxes are replaceable. "
                    "Replace: screenshot images and their captions. Keep frame shapes."),
        ("Slide 5", "Feature heading and body text boxes are replaceable. "
                    "Replace: 6 feature titles + short descriptions. Keep icon shapes."),
        ("Slide 6", "Novelty bullets and future scope text boxes are replaceable. "
                    "Replace: innovation points and future plan text. Keep decorative elements."),
    ]
    for title, guide in replacement_guide:
        out_lines.append(f"\n  {title}:")
        out_lines.append(f"    {guide}")

    out_lines.append("")
    out_lines.append(sep)
    out_lines.append("  END OF ANALYSIS")
    out_lines.append(sep)

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines))

    print(f"[OK] Analysis written to: {OUT_PATH}")
    print(f"     Slides found: {len(prs.slides)}")

if __name__ == "__main__":
    main()
