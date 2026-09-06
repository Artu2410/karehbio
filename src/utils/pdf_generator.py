"""Clinical report export helpers."""

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF


def generate_report(metrics: dict, output_path: str | Path) -> Path:
    """Write a small PDF snapshot of a measurement session."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(text="KarehBio - Informe biomecanico")
    pdf.ln(12)
    pdf.set_font("Helvetica", size=11)
    for name, value in metrics.items():
        pdf.cell(text=f"{name}: {value}")
        pdf.ln(7)
    pdf.output(str(output))
    return output
