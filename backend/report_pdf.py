"""
PulseGuard - report_pdf.py
Builds the downloadable PDF health report with fpdf2 (pure Python: installs
on Windows with pip alone, no GTK or other system programs needed).
Charts are drawn with Matplotlib into memory and placed in the PDF.
"""
from __future__ import annotations

import io
from datetime import datetime

import matplotlib

matplotlib.use("Agg")                      # draw to memory, no window
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from fpdf import FPDF, XPos, YPos  # noqa: E402
from fpdf.fonts import FontFace  # noqa: E402

from health_rules import DISCLAIMER  # noqa: E402

BRAND = (225, 29, 72)        # rose red
DARK = (15, 23, 42)
GREY = (100, 116, 139)
PRIORITY_COLORS = {"Urgent": (220, 38, 38), "Important": (234, 88, 12), "Tip": (13, 148, 136)}


def latin1(text) -> str:
    """The built-in PDF fonts only know Latin-1 characters: replace the rest."""
    s = str(text)
    for a, b in {"–": "-", "—": "-", "’": "'", "‘": "'", "“": '"', "”": '"',
                 "•": "-", "≥": ">=", "≤": "<=", "±": "+/-"}.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "replace").decode("latin-1")


class ReportPDF(FPDF):
    def header(self):
        self.set_fill_color(*BRAND)
        self.rect(0, 0, 210, 18, style="F")
        self.set_xy(10, 5)
        self.set_text_color(255, 255, 255)
        self.set_font("helvetica", "B", 15)
        self.cell(0, 8, "PulseGuard  |  Health check report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(*DARK)
        self.set_y(24)

    def footer(self):
        self.set_y(-20)
        self.set_draw_color(*GREY)
        self.line(10, self.get_y(), 200, self.get_y())
        self.set_x(self.l_margin)
        self.set_font("helvetica", "", 7)
        self.set_text_color(*GREY)
        self.multi_cell(0, 3.5, latin1(DISCLAIMER + f"   Page {self.page_no()}/{{nb}}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(*DARK)


def _fig_to_png(fig) -> io.BytesIO:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


def _signal_chart(snippet: dict) -> io.BytesIO | None:
    if not snippet or not snippet.get("ecg"):
        return None
    ecg = np.asarray(snippet["ecg"], dtype=float)
    ppg = np.asarray(snippet.get("ppg_ir") or [], dtype=float)
    fig, axes = plt.subplots(2, 1, figsize=(7.5, 3.2), sharex=False)
    t_e = np.arange(ecg.size) / snippet.get("fs_ecg", 250)
    axes[0].plot(t_e, ecg, color="#e11d48", lw=0.8)
    axes[0].set_ylabel("ECG (ADC)")
    axes[0].set_title("Signal snippet from this health check", fontsize=9)
    if ppg.size:
        t_p = np.arange(ppg.size) / snippet.get("fs_ppg", 100)
        axes[1].plot(t_p, -(ppg - ppg.mean()), color="#0d9488", lw=0.8)
    axes[1].set_ylabel("PPG IR (inverted)")
    axes[1].set_xlabel("time (s)")
    for ax in axes:
        ax.grid(alpha=0.3)
        ax.tick_params(labelsize=7)
    return _fig_to_png(fig)


def _trend_chart(history: list[dict]) -> io.BytesIO | None:
    pts = [(h.get("date", "")[:16].replace("T", " "), h["measurements"].get("ecg_hr_bpm"), h["measurements"].get("rmssd_ms"))
           for h in history if h.get("measurements")]
    pts = [p for p in pts if p[1] is not None]
    if len(pts) < 2:
        return None
    x = np.arange(len(pts))
    fig, ax1 = plt.subplots(figsize=(7.5, 2.4))
    ax1.plot(x, [p[1] for p in pts], "o-", color="#e11d48", label="Resting HR (bpm)")
    ax1.set_ylabel("HR (bpm)", fontsize=8)
    ax2 = ax1.twinx()
    ax2.plot(x, [p[2] if p[2] is not None else np.nan for p in pts], "s--", color="#6366f1", label="RMSSD (ms)")
    ax2.set_ylabel("RMSSD (ms)", fontsize=8)
    ax1.set_xticks(x, [p[0] for p in pts], rotation=30, fontsize=7)
    ax1.set_title("History of this anonymous user", fontsize=9)
    ax1.grid(alpha=0.3)
    fig.legend(loc="upper left", fontsize=7)
    return _fig_to_png(fig)


def _fmt(v, unit="", nd=0):
    if v is None:
        return "not available"
    return f"{v:.{nd}f}{unit}"


def build_report(session: dict, history: list[dict]) -> bytes:
    pdf = ReportPDF(format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=24)
    pdf.add_page()
    m = session["measurements"]
    adv = session["advice"]

    # ---- summary line ----
    pdf.set_font("helvetica", "", 10)
    pdf.set_text_color(*GREY)
    date = session.get("date", datetime.now().isoformat())[:16].replace("T", " ")
    pdf.cell(0, 6, latin1(f"Anonymous user ID: {session.get('user_id')}    Session: {session.get('session_id')}    Date: {date}"),
             new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(*DARK)
    pdf.ln(2)

    # ---- synthetic warning ----
    if session.get("synthetic"):
        pdf.set_fill_color(124, 58, 237)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 14)
        pdf.cell(0, 10, "SYNTHETIC TEST DATA - NOT A RESULT", align="C", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(*DARK)
        pdf.ln(2)

    # ---- emergency banner ----
    if adv.get("emergency"):
        e = adv["emergency"]
        pdf.set_fill_color(220, 38, 38)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 13)
        pdf.multi_cell(0, 8, latin1("SEEK MEDICAL HELP IMMEDIATELY. " + e["text"]), fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(*DARK)
        pdf.ln(3)

    # ---- measured values ----
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 8, "Measured values", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    rows = [
        ("Resting heart rate (ECG)", _fmt(m.get("ecg_hr_bpm"), " bpm"), "Usual adult range 60-100 bpm (AHA)"),
        ("Heart rate (PPG finger sensor)", _fmt(m.get("ppg_hr_bpm"), " bpm"), "Compared with the ECG value"),
        ("HRV - RMSSD", _fmt(m.get("rmssd_ms"), " ms"), "60 s recording: rough, project-internal value"),
        ("HRV - SDNN", _fmt(m.get("sdnn_ms"), " ms"), "60 s recording: rough, project-internal value"),
        ("SpO2 (experimental)", _fmt(m.get("spo2_pct"), " %"), "UNCALIBRATED - not a medical value"),
        ("Resting state (Model 2)", m.get("rested") or "not available",
         "Decision Tree on HR, SDNN, RMSSD" + (" (SYNTHETIC test model!)" if m.get("model2_synthetic") else "")),
        ("Signal quality", f"{m.get('quality')} %", f"{m.get('good_windows')} of {m.get('windows_seen')} windows accepted by Model 1"),
    ]
    pdf.set_font("helvetica", "", 9)
    with pdf.table(col_widths=(55, 35, 100), text_align=("LEFT", "CENTER", "LEFT"),
                   headings_style=FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=BRAND),
                   line_height=6) as table:
        head = table.row()
        for h in ("Measurement", "Value", "Quality / note"):
            head.cell(h)
        for r in rows:
            row = table.row()
            for c in r:
                row.cell(latin1(c))
    pdf.ln(3)
    verdict = "Sensor-based advice allowed (good reading)." if adv.get("sensor_advice_allowed") else \
        "Reading quality too low: no advice is based on the sensor values. Please measure again."
    pdf.set_font("helvetica", "I", 9)
    pdf.multi_cell(0, 5, latin1("Quality verdict: " + verdict), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)

    chart = _signal_chart(session.get("snippet") or {})
    if chart:
        pdf.image(chart, w=185)
        pdf.ln(2)

    # ---- advice ----
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 8, "Your advice (most important first)", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    for item in adv.get("items", []):
        color = PRIORITY_COLORS.get(item["priority"], GREY)
        pdf.set_fill_color(*color)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("helvetica", "B", 8)
        pdf.cell(22, 6, latin1(item["priority"].upper()), align="C", fill=True)
        pdf.set_text_color(*DARK)
        pdf.set_font("helvetica", "B", 10)
        pdf.cell(0, 6, latin1("  " + item["title"]), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("helvetica", "", 9)
        pdf.multi_cell(0, 5, latin1(item["text"]), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("helvetica", "I", 8)
        pdf.set_text_color(*GREY)
        pdf.multi_cell(0, 4.5, latin1("Why am I seeing this? " + item["why"]), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(37, 99, 235)
        pdf.multi_cell(0, 4.5, latin1("Source: " + item["source_name"]), link=item["source_url"], new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_color(*DARK)
        pdf.ln(2)

    # ---- history ----
    trend = _trend_chart(history)
    if trend:
        pdf.set_font("helvetica", "B", 12)
        pdf.cell(0, 8, "History", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.image(trend, w=185)
    return bytes(pdf.output())
