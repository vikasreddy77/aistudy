"""Generate sample PDFs used for functional testing.

Creates:
* ``sample_material.pdf``  - a 6-page study document (rich, real content).
* ``sample_syllabus.pdf``  - a topic-outline syllabus.
* ``sample_scanned.pdf``   - an image-only PDF (no text layer) to exercise OCR.
* ``not_a_pdf.txt``        - a non-PDF file to exercise upload validation.

Run:  python scripts/make_sample_docs.py
"""
from __future__ import annotations

import io
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(__file__).resolve().parent.parent / "tests" / "assets"

MATERIAL_PAGES = [
    (
        "Chapter 1: Introduction to Photosynthesis",
        "Photosynthesis is the process by which green plants, algae and some bacteria "
        "convert light energy into chemical energy stored in glucose. The overall balanced "
        "equation is: 6CO2 + 6H2O + light energy -> C6H12O6 + 6O2. Photosynthesis takes place "
        "primarily in the chloroplasts of plant cells. Chlorophyll, the green pigment inside "
        "chloroplasts, absorbs light most strongly in the blue and red regions of the visible "
        "spectrum and reflects green light, which is why leaves appear green.\n\n"
        "Definition: Photosynthesis is the light-driven synthesis of carbohydrates from carbon "
        "dioxide and water, releasing oxygen as a by-product.\n\n"
        "Key point: Photosynthesis is the primary source of oxygen in Earth's atmosphere and the "
        "foundation of almost every food chain.",
    ),
    (
        "Chapter 2: The Light-Dependent Reactions",
        "The light-dependent reactions occur in the thylakoid membranes of the chloroplast. "
        "They capture light energy and convert it into the chemical energy carriers ATP and NADPH. "
        "Photosystem II absorbs light at about 680 nm, splits water molecules in a process called "
        "photolysis, and releases oxygen. The electrons travel along an electron transport chain "
        "to Photosystem I (about 700 nm). A proton gradient across the thylakoid membrane drives "
        "ATP synthase, producing ATP by chemiosmosis.\n\n"
        "Important definitions: Photolysis is the light-driven splitting of water into electrons, "
        "protons and oxygen. Chemiosmosis is the movement of ions across a semipermeable membrane "
        "to generate ATP.\n\n"
        "Example: In the light reactions, two water molecules are split to release one molecule of "
        "oxygen gas.",
    ),
    (
        "Chapter 3: The Calvin Cycle (Light-Independent Reactions)",
        "The Calvin cycle takes place in the stroma of the chloroplast and does not require light "
        "directly. It uses ATP and NADPH from the light reactions to fix carbon dioxide into sugar. "
        "The cycle has three stages: carbon fixation, reduction, and regeneration of RuBP. The "
        "enzyme RuBisCO catalyses the fixation of CO2 onto ribulose-1,5-bisphosphate (RuBP) to form "
        "3-phosphoglycerate. For every three CO2 molecules fixed, one molecule of glyceraldehyde-3-"
        "phosphate (G3P) is produced.\n\n"
        "Advantages of the Calvin cycle: it produces stable carbohydrate from atmospheric CO2 and "
        "is independent of direct light. Disadvantages: RuBisCO is slow and can bind oxygen instead "
        "of CO2 in a wasteful process called photorespiration.\n\n"
        "Key point: The Calvin cycle is named after Melvin Calvin, who mapped it using radioactive "
        "carbon-14.",
    ),
    (
        "Chapter 4: Factors Affecting the Rate of Photosynthesis",
        "Four main factors limit the rate of photosynthesis: light intensity, carbon dioxide "
        "concentration, temperature, and water availability. As light intensity increases, the rate "
        "increases until it plateaus because another factor becomes limiting. The law of limiting "
        "factors states that the rate of a process is limited by the factor in shortest supply. "
        "Enzymes such as RuBisCO have an optimum temperature, typically around 25 degrees Celsius in "
        "many plants; above this, denaturation reduces the rate.\n\n"
        "Comparison: C3 plants fix carbon directly via the Calvin cycle, whereas C4 plants first fix "
        "CO2 into a four-carbon compound to reduce photorespiration, and CAM plants fix CO2 at night.",
    ),
    (
        "Chapter 5: Photosynthesis versus Cellular Respiration",
        "Photosynthesis and cellular respiration are complementary processes. Photosynthesis stores "
        "energy in glucose and releases oxygen, while respiration breaks down glucose to release "
        "energy as ATP and produces carbon dioxide and water. Photosynthesis occurs in chloroplasts "
        "and requires light; respiration occurs mainly in mitochondria and happens continuously.\n\n"
        "Exam-oriented summary: Photosynthesis is an endergonic, anabolic, light-dependent process "
        "that reduces CO2. Respiration is an exergonic, catabolic process that oxidises glucose. "
        "Together they cycle carbon and oxygen through the biosphere.",
    ),
    (
        "Chapter 6: Applications and Importance",
        "Photosynthesis underpins agriculture, forestry and the global carbon cycle. Crop yield is "
        "closely linked to photosynthetic efficiency. Artificial photosynthesis aims to mimic the "
        "process to produce clean fuels. Understanding photosynthesis helps address climate change "
        "because plants act as carbon sinks, absorbing carbon dioxide from the atmosphere.\n\n"
        "Key point: Enhancing photosynthetic efficiency in crops is a major goal of modern plant "
        "science and is directly relevant to global food security.",
    ),
]

SYLLABUS_TOPICS = [
    "Unit 1: Introduction to Photosynthesis",
    "Unit 2: Light-Dependent Reactions",
    "Unit 3: The Calvin Cycle and Carbon Fixation",
    "Unit 4: Limiting Factors and Photosynthesis Rate",
    "Unit 5: Photosynthesis versus Cellular Respiration",
    "Unit 6: Applications and Global Importance",
    "Unit 7: Advanced Topics in Quantum Biology of Photosynthesis",
    "Unit 8: Marine Phytoplankton and Oceanic Carbon Cycling",
]


def _write_material(path: Path) -> None:
    doc = fitz.open()
    for title, body in MATERIAL_PAGES:
        page = doc.new_page()
        page.insert_text((72, 80), title, fontsize=16, fontname="helv")
        rect = fitz.Rect(72, 110, 540, 760)
        page.insert_textbox(rect, body, fontsize=11, fontname="helv", align=0)
    doc.save(path)
    doc.close()


def _write_syllabus(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 80), "Course Syllabus: Biology 101 - Photosynthesis", fontsize=15, fontname="helv")
    y = 130
    for topic in SYLLABUS_TOPICS:
        page.insert_text((90, y), topic, fontsize=12, fontname="helv")
        y += 32
    page.insert_text((90, y + 20), "Assessment: final examination with multiple-choice and short-answer questions.", fontsize=11, fontname="helv")
    doc.save(path)
    doc.close()


def _write_scanned(path: Path) -> None:
    """Image-only PDF (no text layer) to exercise the OCR path."""
    text_lines = [
        "PHOTOSYNTHESIS OCR TEST DOCUMENT",
        "",
        "The light-dependent reactions occur in the thylakoid membrane.",
        "Photosystem II splits water and releases oxygen gas.",
        "The Calvin cycle fixes carbon dioxide in the stroma.",
        "RuBisCO is the enzyme that fixes carbon dioxide.",
        "ATP and NADPH are produced during the light reactions.",
    ]
    font = ImageFont.load_default()
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
    except Exception:
        pass

    img = Image.new("RGB", (1700, 2200), "white")
    draw = ImageDraw.Draw(img)
    y = 200
    for line in text_lines:
        draw.text((140, y), line, fill="black", font=font)
        y += 90
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=buffer.getvalue())
    doc.save(path)
    doc.close()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _write_material(OUT_DIR / "sample_material.pdf")
    _write_syllabus(OUT_DIR / "sample_syllabus.pdf")
    _write_scanned(OUT_DIR / "sample_scanned.pdf")
    (OUT_DIR / "not_a_pdf.txt").write_text("This is definitely not a PDF file.", encoding="utf-8")
    for f in sorted(OUT_DIR.iterdir()):
        print(f"created {f.relative_to(OUT_DIR.parent.parent)} ({f.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
