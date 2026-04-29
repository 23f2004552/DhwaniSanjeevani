"""
backend/services/pdf_report.py
================================
Generates a single-page PDF clinical report using ReportLab.
"""
from __future__ import annotations

import io
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image as RLImage, HRFlowable,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT

from backend.database import Recording

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm

# ── Color palette ─────────────────────────────────────────────────────────────
NAVY   = colors.HexColor("#0d1b2a")
CYAN   = colors.HexColor("#00b4d8")
GREEN  = colors.HexColor("#2ecc71")
AMBER  = colors.HexColor("#f59e0b")
RED    = colors.HexColor("#ef4444")
GRAY   = colors.HexColor("#8b949e")
WHITE  = colors.white
BG     = colors.HexColor("#161b22")
BORDER = colors.HexColor("#30363d")


def _classification_color(cls: Optional[str]) -> colors.Color:
    if cls is None:
        return GRAY
    return GREEN if cls.lower() == "normal" else RED


def generate_pdf(recording: Recording, patient_name: str = "") -> bytes:
    """Returns PDF bytes."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=MARGIN,
        title="Dhwani-Sanjeevani Clinical Report",
    )

    styles = getSampleStyleSheet()

    # ── Custom styles ─────────────────────────────────────────────────────────
    title_style = ParagraphStyle(
        "Title", parent=styles["Title"],
        fontSize=20, textColor=CYAN, spaceAfter=2,
        fontName="Helvetica-Bold", alignment=TA_CENTER,
    )
    sub_style = ParagraphStyle(
        "Sub", parent=styles["Normal"],
        fontSize=8, textColor=GRAY, alignment=TA_CENTER, spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "Section", parent=styles["Normal"],
        fontSize=11, textColor=CYAN, fontName="Helvetica-Bold",
        spaceBefore=10, spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["Normal"],
        fontSize=9, textColor=colors.HexColor("#c9d1d9"), leading=14,
    )
    disclaimer_style = ParagraphStyle(
        "Disclaimer", parent=styles["Normal"],
        fontSize=7, textColor=AMBER, alignment=TA_CENTER, leading=11,
    )

    story = []

    # ── Header ────────────────────────────────────────────────────────────────
    story.append(Paragraph("🫀 Dhwani-Sanjeevani", title_style))
    story.append(Paragraph("AI-Assisted Cardiac Acoustic Analysis Report", sub_style))
    story.append(HRFlowable(width="100%", thickness=1, color=BORDER, spaceAfter=10))

    # ── Patient / Recording info ───────────────────────────────────────────────
    story.append(Paragraph("Patient & Recording Information", section_style))

    info_data = [
        ["Patient Name",  patient_name or "—",
         "Recording Date", recording.timestamp.strftime("%d %b %Y") if recording.timestamp else "—"],
        ["File",          recording.filename or "—",
         "Time",          recording.timestamp.strftime("%H:%M:%S UTC") if recording.timestamp else "—"],
        ["Duration",      f"{recording.duration_s:.1f} s" if recording.duration_s else "—",
         "Sample Rate",   f"{recording.sample_rate} Hz" if recording.sample_rate else "—"],
    ]

    info_table = Table(info_data, colWidths=[35*mm, 60*mm, 35*mm, 55*mm])
    info_table.setStyle(TableStyle([
        ("FONTNAME",  (0,0), (-1,-1), "Helvetica"),
        ("FONTSIZE",  (0,0), (-1,-1), 8.5),
        ("TEXTCOLOR", (0,0), (-1,-1), colors.HexColor("#c9d1d9")),
        ("FONTNAME",  (0,0), (0,-1), "Helvetica-Bold"),
        ("FONTNAME",  (2,0), (2,-1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0,0), (0,-1), CYAN),
        ("TEXTCOLOR", (2,0), (2,-1), CYAN),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [colors.HexColor("#161b22"), colors.HexColor("#0d1117")]),
        ("GRID", (0,0), (-1,-1), 0.3, BORDER),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 8))

    # ── Vitals ────────────────────────────────────────────────────────────────
    story.append(Paragraph("Cardiac Vitals", section_style))

    vitals_data = [
        ["Vital", "Value", "Unit", "Description"],
        ["Heart Rate (BPM)",   f"{recording.bpm:.1f}" if recording.bpm else "—", "BPM",  "Beats per minute from S1–S1 interval"],
        ["S1/S2 Amplitude Ratio", f"{recording.s1_s2_ratio:.3f}" if recording.s1_s2_ratio else "—", "—", "Ratio of S1 to S2 peak amplitudes"],
        ["Systole Duration",   f"{recording.systole_ms:.0f}" if recording.systole_ms else "—", "ms", "S1 → S2 interval"],
        ["Diastole Duration",  f"{recording.diastole_ms:.0f}" if recording.diastole_ms else "—", "ms", "S2 → next S1 interval"],
        ["Dominant Frequency", f"{recording.dominant_freq_hz:.1f}" if recording.dominant_freq_hz else "—", "Hz", "Spectral peak in cardiac band"],
    ]

    vitals_table = Table(vitals_data, colWidths=[50*mm, 25*mm, 15*mm, None])
    vitals_table.setStyle(TableStyle([
        ("FONTNAME",     (0,0), (-1,0),  "Helvetica-Bold"),
        ("FONTSIZE",     (0,0), (-1,-1), 8.5),
        ("TEXTCOLOR",    (0,0), (-1,0),  CYAN),
        ("TEXTCOLOR",    (0,1), (-1,-1), colors.HexColor("#c9d1d9")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.HexColor("#161b22"), colors.HexColor("#0d1117")]),
        ("BACKGROUND",   (0,0), (-1,0),  colors.HexColor("#0d1b2a")),
        ("GRID",         (0,0), (-1,-1), 0.3, BORDER),
        ("TOPPADDING",   (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0), (-1,-1), 4),
    ]))
    story.append(vitals_table)
    story.append(Spacer(1, 8))

    # ── Waveform image ────────────────────────────────────────────────────────
    if recording.filepath and Path(recording.filepath).exists():
        try:
            import librosa
            import numpy as np
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt

            story.append(Paragraph("Full Waveform", section_style))
            
            y, sr = librosa.load(recording.filepath, sr=None)
            time_axis = np.linspace(0, len(y) / sr, num=len(y))
            
            fig = plt.figure(figsize=(12, 3), facecolor='#0d1117')
            ax = fig.add_axes([0, 0, 1, 1])
            ax.set_facecolor('#0d1117')
            
            # Grid
            ax.grid(color='#30363d', linestyle='-', linewidth=0.5, alpha=0.6)
            ax.set_xticks(np.linspace(0, time_axis[-1], 11))
            ax.set_yticks(np.linspace(-max(abs(y) if len(y) > 0 else [1]), max(abs(y) if len(y) > 0 else [1]), 7))
            
            # Zero line
            ax.axhline(0, color='#8b949e', linewidth=1, alpha=0.25)
            
            # Waveform
            ax.plot(time_axis, y, color='#00b4d8', linewidth=0.8, alpha=0.9)
            
            # Formatting bounds
            ax.set_xlim(0, time_axis[-1])
            y_max = max(abs(y)) if len(y) > 0 else 1
            ax.set_ylim(-y_max * 1.1, y_max * 1.1)
            
            # Peaks
            s1_peaks = recording.s1_peaks()
            if s1_peaks:
                s1_times = [p / sr for p in s1_peaks if p < len(y)]
                s1_vals = [y[p] for p in s1_peaks if p < len(y)]
                ax.scatter(s1_times, s1_vals, color='#00b4d8', edgecolors='white', linewidths=0.8, s=30, zorder=3)
                for t, val in zip(s1_times, s1_vals):
                    ax.annotate("S1", (t, val), xytext=(6, 2), textcoords="offset points", color='white', fontsize=9, fontweight='bold', zorder=4)
                    
            s2_peaks = recording.s2_peaks()
            if s2_peaks:
                s2_times = [p / sr for p in s2_peaks if p < len(y)]
                s2_vals = [y[p] for p in s2_peaks if p < len(y)]
                ax.scatter(s2_times, s2_vals, color='#10b981', edgecolors='white', linewidths=0.8, s=25, zorder=3)
                for t, val in zip(s2_times, s2_vals):
                    ax.annotate("S2", (t, val), xytext=(6, -10), textcoords="offset points", color='white', fontsize=9, fontweight='bold', zorder=4)
            
            # Axis labels
            ax.text(0.01, 0.05, "0.0s", transform=ax.transAxes, color='#8b949e', fontsize=9, fontfamily='monospace', verticalalignment='bottom')
            ax.text(0.99, 0.05, f"{time_axis[-1]:.1f}s", transform=ax.transAxes, color='#8b949e', fontsize=9, fontfamily='monospace', horizontalalignment='right', verticalalignment='bottom')
            
            # Clean up axes
            ax.set_xticklabels([])
            ax.set_yticklabels([])
            ax.tick_params(axis='both', which='both', length=0)
            
            for spine in ax.spines.values():
                spine.set_color('#30363d')
                spine.set_linewidth(1)
            
            wave_buf = io.BytesIO()
            plt.savefig(wave_buf, format='png', facecolor=fig.get_facecolor(), edgecolor='none', dpi=150, bbox_inches='tight', pad_inches=0.05)
            plt.close(fig)
            wave_buf.seek(0)
            
            wave_img = RLImage(wave_buf, width=165*mm, height=45*mm)
            story.append(wave_img)
            story.append(Spacer(1, 8))
        except Exception as e:
            print(f"Waveform generation error: {e}")


    # ── Spectrogram image ─────────────────────────────────────────────────────
    if recording.spectrogram_path and Path(recording.spectrogram_path).exists():
        story.append(Paragraph("Mel-Spectrogram (AI Input View)", section_style))
        spec_img = RLImage(recording.spectrogram_path, width=165*mm, height=55*mm)
        story.append(spec_img)
        story.append(Spacer(1, 8))

    # ── Disclaimer ────────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=1, color=BORDER, spaceBefore=6))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "⚠ MEDICAL DISCLAIMER: This report is generated by an AI system for research and educational "
        "purposes only. It is NOT a medical device and must NOT be used for clinical diagnosis or "
        "treatment decisions. Always consult a qualified cardiologist for medical advice.",
        disclaimer_style,
    ))
    story.append(Paragraph(
        f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}  ·  "
        "Dhwani-Sanjeevani v1.0  ·  MIT School of Computing",
        ParagraphStyle("Footer", parent=body_style, fontSize=6.5, textColor=GRAY, alignment=TA_CENTER),
    ))

    doc.build(story)
    return buf.getvalue()
