"""
Generate Comprehensive Standard Operating Procedure (SOP) for CHERRY_SPC.py
Generates a multi-page publication-quality PDF using ReportLab.
"""

import os
import sys
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable, Image
)
from reportlab.pdfgen import canvas

class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas for dynamic 'Page X of Y' footers and running headers."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        if self._pageNumber == 1:
            # Draw decorative border on cover page
            self.saveState()
            self.setStrokeColor(colors.HexColor("#E11D48"))
            self.setLineWidth(3)
            self.rect(36, 36, 595.27 - 72, 841.89 - 72)
            self.setStrokeColor(colors.HexColor("#0F172A"))
            self.setLineWidth(0.8)
            self.rect(40, 40, 595.27 - 80, 841.89 - 80)
            self.restoreState()
            return

        self.saveState()
        self.setFont("Helvetica-Bold", 7.5)
        self.setFillColor(colors.HexColor("#0F172A"))
        self.drawString(54, 802, "CHERRY PRECISION PRODUCTS")
        self.setFont("Helvetica", 7.5)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(185, 802, "|  STANDARD OPERATING PROCEDURE: CHERRY_SPC.py WORKSTATION")
        self.drawRightString(541, 802, "SOP-QC-SPC-001  ·  REV 2.4")

        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.6)
        self.line(54, 794, 541, 794)

        # Footer
        self.line(54, 44, 541, 44)
        self.setFont("Helvetica-Bold", 7)
        self.setFillColor(colors.HexColor("#DC2626"))
        self.drawString(54, 32, "STRICTLY CONFIDENTIAL")
        self.setFont("Helvetica", 7)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(145, 32, "·  Quality Assurance & Metrology Division  ·  Factory Internal Use Only")
        self.drawRightString(541, 32, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def create_callout_box(title, text, kind="info", width=487):
    """Creates a stylized professional callout container."""
    palette = {
        "info": {
            "bg": "#F8FAFC",
            "border": "#0284C7",
            "title_color": "#0369A1",
            "tag": "NOTE / BEST PRACTICE"
        },
        "warn": {
            "bg": "#FFFBEB",
            "border": "#D97706",
            "title_color": "#B45309",
            "tag": "OPERATIONAL CAUTION"
        },
        "critical": {
            "bg": "#FEF2F2",
            "border": "#DC2626",
            "title_color": "#991B1B",
            "tag": "CRITICAL REQUIREMENT"
        },
        "success": {
            "bg": "#ECFDF5",
            "border": "#059669",
            "title_color": "#047857",
            "tag": "QUALITY VERIFICATION"
        }
    }
    cfg = palette.get(kind, palette["info"])
    
    t_style = ParagraphStyle(
        'CalloutTitle',
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor(cfg["title_color"])
    )
    b_style = ParagraphStyle(
        'CalloutBody',
        fontName='Helvetica',
        fontSize=8,
        leading=11.5,
        textColor=colors.HexColor("#1E293B")
    )
    
    cell_content = [
        Paragraph(f"<b>[{cfg['tag']}]</b> &nbsp; {title}", t_style),
        Spacer(1, 3),
        Paragraph(text, b_style)
    ]
    
    t = Table([[cell_content]], colWidths=[width])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor(cfg["bg"])),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor(cfg["border"])),
        ('LINEBEFORE', (0,0), (0,-1), 4, colors.HexColor(cfg["border"])),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
    ]))
    return t


def build_sop_pdf(output_path):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )

    styles = getSampleStyleSheet()

    # Custom Styles
    title_style = ParagraphStyle(
        'CoverTitle',
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#0F172A"),
        alignment=1
    )
    subtitle_style = ParagraphStyle(
        'CoverSubtitle',
        fontName='Helvetica',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#E11D48"),
        alignment=1
    )
    h1_style = ParagraphStyle(
        'Header1',
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True
    )
    h2_style = ParagraphStyle(
        'Header2',
        fontName='Helvetica-Bold',
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=10,
        spaceAfter=4,
        keepWithNext=True
    )
    body_style = ParagraphStyle(
        'BodyDark',
        fontName='Helvetica',
        fontSize=8.5,
        leading=12.5,
        textColor=colors.HexColor("#334155"),
        spaceAfter=5
    )
    body_bold = ParagraphStyle(
        'BodyBold',
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=12.5,
        textColor=colors.HexColor("#0F172A")
    )
    code_style = ParagraphStyle(
        'CodeStyle',
        fontName='Courier',
        fontSize=7.5,
        leading=10.5,
        textColor=colors.HexColor("#0F172A")
    )
    table_cell = ParagraphStyle(
        'TableCell',
        fontName='Helvetica',
        fontSize=7.5,
        leading=10.5,
        textColor=colors.HexColor("#1E293B")
    )
    table_cell_bold = ParagraphStyle(
        'TableCellBold',
        fontName='Helvetica-Bold',
        fontSize=7.5,
        leading=10.5,
        textColor=colors.HexColor("#0F172A")
    )
    table_cell_header = ParagraphStyle(
        'TableCellHeader',
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=11,
        textColor=colors.white
    )

    story = []

    # =========================================================================
    # COVER PAGE
    # =========================================================================
    story.append(Spacer(1, 40))

    logo_path = r"d:\cherry_spc_project\CHERRY_SPC\settings\cherry_full_logo.png"
    if os.path.exists(logo_path):
        try:
            story.append(Image(logo_path, width=220, height=65))
            story.append(Spacer(1, 20))
        except Exception:
            pass

    story.append(Paragraph("STANDARD OPERATING PROCEDURE", title_style))
    story.append(Spacer(1, 8))
    story.append(Paragraph("CHERRY SPC INDUSTRIAL METROLOGY & PROCESS CONTROL WORKSTATION", subtitle_style))
    story.append(Spacer(1, 15))

    badge_data = [[
        Paragraph("<b>DOCUMENT NO:</b> SOP-QC-SPC-001", body_style),
        Paragraph("<b>EFFECTIVE DATE:</b> 21-NOV-2026", body_style),
        Paragraph("<b>REVISION:</b> v2.4 (Bulletproof)", body_style)
    ]]
    badge_tab = Table(badge_data, colWidths=[162, 162, 163])
    badge_tab.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F1F5F9")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#CBD5E1")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(badge_tab)
    story.append(Spacer(1, 25))

    meta_rows = [
        [Paragraph("Target Software System", table_cell_bold), Paragraph("<b>CHERRY_SPC.py</b> (Python 3 / CustomTkinter Desktop Client)", table_cell)],
        [Paragraph("Hardware Infrastructure", table_cell_bold), Paragraph("Pneumatic Air Gauge / Arduino LVDT Sensor, ESP32 Slave (UART) + Master (USB)", table_cell)],
        [Paragraph("Intended Audience", table_cell_bold), Paragraph("Quality Engineers, Metrology Technicians, CNC Operators, QA Supervisors, Plant Admins", table_cell)],
        [Paragraph("Regulatory Compliance", table_cell_bold), Paragraph("ISO 9001:2015 Clause 9.1 (Monitoring & Measurement), IATF 16949 SPC Manual 2nd Edition", table_cell)],
        [Paragraph("Author / Prepared By", table_cell_bold), Paragraph("Quality Assurance Metrology Engineering Team — Cherry Precision Products", table_cell)],
        [Paragraph("Approved By", table_cell_bold), Paragraph("Head of Quality & Metrology / Plant Technical Director", table_cell)],
    ]
    t_meta = Table(meta_rows, colWidths=[150, 337])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,-1), colors.HexColor("#F8FAFC")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 30))

    story.append(create_callout_box(
        "OPERATIONAL MANDATE",
        "This Standard Operating Procedure strictly governs the configuration, calibration, measurement routine, "
        "statistical validation, and data governance for all pneumatic air gauges connected to the CHERRY_SPC workstation. "
        "Zero deviation from this procedure is permitted without prior written sign-off from the QA Metrology Lead.",
        "critical"
    ))
    story.append(Spacer(1, 40))

    toc_title = ParagraphStyle('TOCTitle', fontName='Helvetica-Bold', fontSize=10, textColor=colors.HexColor("#0F172A"))
    toc_data = [
        [Paragraph("<b>SECTION 1:</b> System Architecture & Hardware Dataflow", toc_title), Paragraph("Page 2", body_style)],
        [Paragraph("<b>SECTION 2:</b> Pre-Operational Setup & Workstation Launch", toc_title), Paragraph("Page 2", body_style)],
        [Paragraph("<b>SECTION 3:</b> Plant Masters & Dimensional Parameter Setup", toc_title), Paragraph("Page 3", body_style)],
        [Paragraph("<b>SECTION 4:</b> Live Inspection Routine & Grading Standards", toc_title), Paragraph("Page 3", body_style)],
        [Paragraph("<b>SECTION 5:</b> Statistical Process Control (SPC) Analytics & Indices", toc_title), Paragraph("Page 4", body_style)],
        [Paragraph("<b>SECTION 6:</b> Historical Records, Shift Filtering & Audit Export", toc_title), Paragraph("Page 5", body_style)],
        [Paragraph("<b>SECTION 7:</b> Shift Schedules, Scheduled Breaks & Inactivity Alarms", toc_title), Paragraph("Page 5", body_style)],
        [Paragraph("<b>SECTION 8:</b> Preventive Maintenance & Troubleshooting Matrix", toc_title), Paragraph("Page 6", body_style)],
    ]
    t_toc = Table(toc_data, colWidths=[400, 87])
    t_toc.setStyle(TableStyle([
        ('LINEBELOW', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t_toc)

    # =========================================================================
    # SECTION 1: SYSTEM ARCHITECTURE
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 1: SYSTEM ARCHITECTURE & DATA LINK TOPOLOGY", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E11D48"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The Cherry Precision SPC Workstation implements an industrial-grade dual-tier hardware architecture "
        "designed for high-throughput, low-latency dimensional telemetry with zero data loss:",
        body_style
    ))

    arch_rows = [
        [Paragraph("Subsystem", table_cell_header), Paragraph("Hardware Interface", table_cell_header), Paragraph("Protocol & Specifications", table_cell_header), Paragraph("Operational Function", table_cell_header)],
        [Paragraph("Air Gauge / LVDT", table_cell_bold), Paragraph("Differential Pressure Sensor", table_cell), Paragraph("Pneumatic nozzle 0.5–2.0 bar", table_cell), Paragraph("Measures physical component bore / OD", table_cell)],
        [Paragraph("Machine Controller", table_cell_bold), Paragraph("Arduino / Industrial MCU", table_cell), Paragraph("UART 9600 8N1 (59-byte fixed ASCII)", table_cell), Paragraph("Samples LVDT, packages inspection telegram", table_cell)],
        [Paragraph("ESP32 Slave", table_cell_bold), Paragraph("GPIO 16 (RX) / GPIO 17 (TX)", table_cell), Paragraph("Flash LittleFS Queue (/q_X.txt)", table_cell), Paragraph("Buffering up to 20,000 readings; TCP Server:6000", table_cell)],
        [Paragraph("Local Wi-Fi Network", table_cell_bold), Paragraph("2.4 GHz 802.11 b/g/n (Dongle)", table_cell), Paragraph("TCP Socket Port 6000 (Local LAN)", table_cell), Paragraph("100% offline peer-to-peer data streaming", table_cell)],
        [Paragraph("ESP32 Master", table_cell_bold), Paragraph("Silicon Labs CP2102 / CH340 USB", table_cell), Paragraph("115200 baud, 20ms USB Pacing", table_cell), Paragraph("FreeRTOS Core 0 drain, Core 1 serial stream", table_cell)],
        [Paragraph("PC Workstation", table_cell_bold), Paragraph("CHERRY_SPC.py Desktop App", table_cell), Paragraph("SQLite3 Local DB (app_data.db)", table_cell), Paragraph("Real-time live plotting, SPC calculations, PDF export", table_cell)]
    ]
    t_arch = Table(arch_rows, colWidths=[90, 115, 132, 150])
    t_arch.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_arch)
    story.append(Spacer(1, 8))

    story.append(Paragraph("Telemetric Data Telegram Structure (59 Bytes Fixed-Width ASCII)", h2_style))
    story.append(Paragraph(
        "Each inspection measurement is transmitted from the gauge in a strictly validated 59-character packet formatted as follows:",
        body_style
    ))
    
    pkt_def = [
        [Paragraph("Byte Offset", table_cell_header), Paragraph("Length", table_cell_header), Paragraph("Field Name", table_cell_header), Paragraph("Example Content", table_cell_header), Paragraph("Technical Definition", table_cell_header)],
        [Paragraph("0", table_cell_bold), Paragraph("1", table_cell), Paragraph("Frame Start", table_cell_bold), Paragraph("*", code_style), Paragraph("Start of frame delimiter (mandatory)", table_cell)],
        [Paragraph("1 - 6", table_cell_bold), Paragraph("6", table_cell), Paragraph("Time Stamp", table_cell), Paragraph("083015", code_style), Paragraph("HHMMSS (24-hour machine clock)", table_cell)],
        [Paragraph("7", table_cell_bold), Paragraph("1", table_cell), Paragraph("Delimiter", table_cell), Paragraph("[Space]", code_style), Paragraph("Field separator", table_cell)],
        [Paragraph("8 - 13", table_cell_bold), Paragraph("6", table_cell), Paragraph("Date Stamp", table_cell), Paragraph("211124", code_style), Paragraph("DDMMYY (Day-Month-Year format)", table_cell)],
        [Paragraph("14 - 16", table_cell_bold), Paragraph("3", table_cell), Paragraph("Air Gauge ID", table_cell), Paragraph("010", code_style), Paragraph("Station air gauge unit code", table_cell)],
        [Paragraph("17 - 18", table_cell_bold), Paragraph("2", table_cell), Paragraph("Channel No", table_cell), Paragraph("01", code_style), Paragraph("Inspection transducer channel (CH-01 to CH-08)", table_cell)],
        [Paragraph("19 - 20", table_cell_bold), Paragraph("2", table_cell), Paragraph("Offset Code", table_cell), Paragraph("00", code_style), Paragraph("Calibration master setting offset index", table_cell)],
        [Paragraph("21", table_cell_bold), Paragraph("1", table_cell), Paragraph("Delimiter", table_cell), Paragraph("[Space]", code_style), Paragraph("Field separator", table_cell)],
        [Paragraph("22 - 28", table_cell_bold), Paragraph("7", table_cell), Paragraph("Drawing Val", table_cell), Paragraph("0260000", code_style), Paragraph("Nominal target dimension (e.g. 26.0000 mm)", table_cell)],
        [Paragraph("29 - 30", table_cell_bold), Paragraph("2", table_cell), Paragraph("Delimiter", table_cell), Paragraph("[Spaces]", code_style), Paragraph("Padding spaces", table_cell)],
        [Paragraph("31 - 37", table_cell_bold), Paragraph("7", table_cell), Paragraph("Actual Reading", table_cell_bold), Paragraph("0260307", code_style), Paragraph("Actual dimension measured (e.g. 26.0307 mm)", table_cell)],
        [Paragraph("38", table_cell_bold), Paragraph("1", table_cell), Paragraph("Status Flag", table_cell_bold), Paragraph("A / B / C", code_style), Paragraph("A = ACCEPTED, B = REJECTED, C = REWORK", table_cell)],
        [Paragraph("39 - 48", table_cell_bold), Paragraph("10", table_cell), Paragraph("Component ID", table_cell), Paragraph("CMP-4401 ", code_style), Paragraph("Part number barcode / ID string", table_cell)],
        [Paragraph("49 - 51", table_cell_bold), Paragraph("3", table_cell), Paragraph("Operator ID", table_cell), Paragraph("001", code_style), Paragraph("Active operator badge number", table_cell)],
        [Paragraph("52 - 53", table_cell_bold), Paragraph("2", table_cell), Paragraph("CNC Machine ID", table_cell), Paragraph("01", code_style), Paragraph("Machine cell identifier", table_cell)],
        [Paragraph("54 - 57", table_cell_bold), Paragraph("4", table_cell), Paragraph("Telemetry Spare", table_cell), Paragraph("0101", code_style), Paragraph("Supplementary sensor flags", table_cell)],
        [Paragraph("58", table_cell_bold), Paragraph("1", table_cell), Paragraph("Frame End", table_cell_bold), Paragraph("#", code_style), Paragraph("End of frame delimiter (mandatory)", table_cell)]
    ]
    t_pkt = Table(pkt_def, colWidths=[65, 45, 95, 80, 202])
    t_pkt.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1E293B")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_pkt)

    # =========================================================================
    # SECTION 2: WORKSTATION LAUNCH & AUTHENTICATION
    # =========================================================================
    story.append(Spacer(1, 10))
    story.append(Paragraph("SECTION 2: PRE-OPERATIONAL SETUP & WORKSTATION LAUNCH", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E11D48"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "<b>2.1 Physical Connections:</b><br/>"
        "1. Ensure the pneumatic air supply regulator is dialed to <b>5.5 ± 0.2 bar</b> dry filtered compressed air.<br/>"
        "2. Connect the ESP32 Master via USB cable to an authorized PC workstation USB 3.0 port.<br/>"
        "3. Power on the 4G Wi-Fi dongle / local router. Verify that both ESP32 Slave and Master connect to the Wi-Fi network.<br/>"
        "4. Confirm the ESP32 Master status LED indicates solid green Wi-Fi connection.",
        body_style
    ))
    story.append(Paragraph(
        "<b>2.2 Application Startup:</b><br/>"
        "Launch the desktop workstation from the desktop shortcut or command line:<br/>"
        "<font face='Courier' size='7.5'>python CHERRY_SPC.py</font><br/>"
        "The system performs automated initialization of the SQLite databases (<code>app_data.db</code>, <code>component_setup.db</code>) "
        "and displays the secure login interface.",
        body_style
    ))
    story.append(Paragraph(
        "<b>2.3 User Roles & Privilege Matrix:</b>",
        body_style
    ))

    roles_data = [
        [Paragraph("Role", table_cell_header), Paragraph("Default Login", table_cell_header), Paragraph("Assigned Privileges & System Access", table_cell_header)],
        [Paragraph("ADMIN", table_cell_bold), Paragraph("admin / [Set on setup]", table_cell), Paragraph("Full access: Master configurations, tolerance edits, database backup, operator setup, shift timings, calibration overrides.", table_cell)],
        [Paragraph("SUPERVISOR", table_cell_bold), Paragraph("Assigned by Admin", table_cell), Paragraph("Production monitoring, batch lot closure, out-of-control chart acknowledgments, Excel/PDF report generation.", table_cell)],
        [Paragraph("OPERATOR", table_cell_bold), Paragraph("Badge ID selection", table_cell), Paragraph("Restricted to live measurement screen, component selection, real-time grading inspection, and shift sign-in.", table_cell)]
    ]
    t_roles = Table(roles_data, colWidths=[90, 115, 282])
    t_roles.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_roles)
    story.append(Spacer(1, 6))

    story.append(create_callout_box(
        "EMERGENCY CREDENTIAL RECOVERY",
        "If an Admin password is lost or locked, click <b>'Forgot Password?'</b> on the login screen. "
        "The technician authorization dialog requires an accredited Cherry Precision Service ID (e.g. <code>CHERRY-SVC-001</code> to <code>010</code>) "
        "and service key. This unlocks secure password reset without wiping historical inspection databases.",
        "info"
    ))

    # =========================================================================
    # SECTION 3: PLANT MASTERS & PARAMETER SETUP
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 3: PLANT MASTERS & DIMENSIONAL PARAMETER SETUP", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E11D48"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "Before commencing inspection on a production batch, Quality Engineers must configure the Plant Masters via the "
        "<b>Component & Settings</b> module. Master dimensional parameters govern the real-time pass/fail evaluation algorithm.",
        body_style
    ))

    masters_data = [
        [Paragraph("Configuration Master", table_cell_header), Paragraph("Mandatory Fields Required", table_cell_header), Paragraph("Validation Rules & Engineering Guidelines", table_cell_header)],
        [Paragraph("Item Master", table_cell_bold), Paragraph("Part Number, Part Description, Customer Name, Drawing Rev", table_cell), Paragraph("Part Number must be unique. Drawing revision must match approved engineering drawing level.", table_cell)],
        [Paragraph("Component Setup", table_cell_bold), Paragraph("Nominal Drawing Value, Upper Spec Limit (USL), Lower Spec Limit (LSL)", table_cell), Paragraph("Tolerances specified in mm. Example: Nominal 26.0000 mm, USL +0.0150 mm, LSL -0.0150 mm.", table_cell)],
        [Paragraph("Air Gauge Master", table_cell_bold), Paragraph("Air Gauge ID, Transducer Serial, Channel Mapping (CH 01–08)", table_cell), Paragraph("Maps physical pneumatic nozzles to software channels. Enforces calibration frequency limits.", table_cell)],
        [Paragraph("Machine Master", table_cell_bold), Paragraph("Machine Code (e.g. CNC-01), Cell Line, Bay Location", table_cell), Paragraph("Identifies production source for root-cause SPC traceability and scrap sorting.", table_cell)],
        [Paragraph("Operator Master", table_cell_bold), Paragraph("Operator Badge ID, Full Name, Department, Authorized Shift", table_cell), Paragraph("Requires minimum operator training badge prior to granting live inspection authorization.", table_cell)]
    ]
    t_masters = Table(masters_data, colWidths=[110, 160, 217])
    t_masters.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_masters)
    story.append(Spacer(1, 8))

    story.append(create_callout_box(
        "PNEUMATIC ZERO & SPAN CALIBRATION MANDATE",
        "Every air gauge channel must undergo dual-point master calibration at the start of every shift (every 8 hours):<br/>"
        "1. <b>Zero Setting:</b> Insert High Master Setting Ring and adjust channel offset until reading equals High Master value.<br/>"
        "2. <b>Span Verification:</b> Insert Low Master Setting Ring and verify display reflects Low Master value within ±0.001 mm.<br/>"
        "3. Record calibration verification in the software by clicking <b>'Calibrate Channel'</b>.",
        "warn"
    ))

    # =========================================================================
    # SECTION 4: LIVE INSPECTION ROUTINE & GRADING
    # =========================================================================
    story.append(Spacer(1, 10))
    story.append(Paragraph("SECTION 4: LIVE INSPECTION ROUTINE & GRADING STANDARDS", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E11D48"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "<b>4.1 Pre-Inspection Verification:</b><br/>"
        "1. On the <b>Live Inspection</b> tab, select the active <b>Component ID</b>, <b>CNC Machine ID</b>, and <b>Operator ID</b>.<br/>"
        "2. Select the Master ESP32 COM port from the dropdown (e.g. <code>COM3</code>, <code>COM4</code>) and click <b>'CONNECT'</b>.<br/>"
        "3. Verify the connection indicator illuminates <b>SOLID GREEN: 'CONNECTED (115200)'</b> and RSSI signal displays ≥ -70 dBm.",
        body_style
    ))
    story.append(Paragraph(
        "<b>4.2 Step-by-Step Measurement Execution:</b><br/>"
        "1. Wipe the workpiece bore or outer diameter thoroughly using a lint-free cloth and solvent to eliminate coolant film or swarf.<br/>"
        "2. Clean the air gauge spindle / plug nozzle using dry filtered compressed air.<br/>"
        "3. Gently guide the workpiece over the air plug until fully seated on the reference locator stop.<br/>"
        "4. Allow <b>0.5 seconds</b> for pneumatic backpressure stabilization.<br/>"
        "5. Depress the foot pedal or machine trigger. The 59-byte telegram is received and evaluated within <b>45 milliseconds</b>.",
        body_style
    ))

    grade_rows = [
        [Paragraph("Grading Result", table_cell_header), Paragraph("Tolerance Criteria", table_cell_header), Paragraph("UI Indicator", table_cell_header), Paragraph("Operator Action Required", table_cell_header)],
        [Paragraph("ACCEPTED", table_cell_bold), Paragraph("LSL ≤ Reading ≤ USL", table_cell), Paragraph("GREEN Glow & Beep", table_cell_bold), Paragraph("Place component in designated finished goods bin. Continue production.", table_cell)],
        [Paragraph("REWORK", table_cell_bold), Paragraph("Reading > USL (OD) or Reading < LSL (Bore)", table_cell), Paragraph("YELLOW Card & Warning", table_cell_bold), Paragraph("Tag part with Yellow Rework Ticket. Move to secondary CNC machining bay.", table_cell)],
        [Paragraph("REJECTED", table_cell_bold), Paragraph("Reading < LSL (OD) or Reading > USL (Bore)", table_cell), Paragraph("RED Flash & Continuous Siren", table_cell_bold), Paragraph("Immediate scrap. Segregate part into red locked scrap bin. Log reject cause.", table_cell)]
    ]
    t_grade = Table(grade_rows, colWidths=[90, 130, 110, 157])
    t_grade.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_grade)

    # =========================================================================
    # SECTION 5: STATISTICAL PROCESS CONTROL (SPC)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 5: STATISTICAL PROCESS CONTROL (SPC) ANALYTICS", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E11D48"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The CHERRY_SPC workstation computes real-time statistical capability indices conforming to ISO 22514-1 and AIAG SPC guidelines. "
        "Subgroup sample size is configurable from <b>n = 2 to n = 10</b> (standard production subgroup: <b>n = 5</b>).",
        body_style
    ))

    spc_math = [
        [Paragraph("Statistical Metric", table_cell_header), Paragraph("Mathematical Formula", table_cell_header), Paragraph("Target Benchmark", table_cell_header), Paragraph("Quality Interpretation & Corrective Trigger", table_cell_header)],
        [
            Paragraph("Mean (&mu; or X&#772;)", table_cell_bold),
            Paragraph("X&#772; = (&sum; X<sub>i</sub>) / n", code_style),
            Paragraph("= Nominal Target", table_cell),
            Paragraph("Process centering target. Deviation indicates tooling wear or thermal drift.", table_cell)
        ],
        [
            Paragraph("Std Deviation (&sigma;)", table_cell_bold),
            Paragraph("&sigma; = &radic;[ &sum;(X<sub>i</sub> - X&#772;)<sup>2</sup> / (N - 1) ]", code_style),
            Paragraph("Minimization", table_cell),
            Paragraph("Quantifies total inherent process dispersion and machine repeatability vibration.", table_cell)
        ],
        [
            Paragraph("Process Capability (Cp)", table_cell_bold),
            Paragraph("Cp = (USL - LSL) / (6&sigma;)", code_style),
            Paragraph("Cp ≥ 1.33<br/>(1.67 for critical)", table_cell_bold),
            Paragraph("Potential capability assuming perfect centering. If Cp < 1.33, machine cannot hold tolerance.", table_cell)
        ],
        [
            Paragraph("Capability Index (Cpk)", table_cell_bold),
            Paragraph("Cpk = min[ (USL - X&#772;)/(3&sigma;), (X&#772; - LSL)/(3&sigma;) ]", code_style),
            Paragraph("Cpk ≥ 1.33<br/>(1.67 for critical)", table_cell_bold),
            Paragraph("Actual capability accounting for centering offset. Primary production release metric.", table_cell)
        ],
        [
            Paragraph("Process Performance (Ppk)", table_cell_bold),
            Paragraph("Ppk = min[ (USL - X&#773;)/(3s<sub>total</sub>), (X&#773; - LSL)/(3s<sub>total</sub>) ]", code_style),
            Paragraph("Ppk ≥ 1.33", table_cell_bold),
            Paragraph("Long-term performance across multiple shifts, batches, and temperature cycles.", table_cell)
        ]
    ]
    t_spc = Table(spc_math, colWidths=[105, 150, 85, 147])
    t_spc.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_spc)
    story.append(Spacer(1, 8))

    story.append(Paragraph("Western Electric Rules for Process Instability", h2_style))
    story.append(Paragraph(
        "When an X-bar chart displays any of the following patterns, the software triggers an automated <b>'OUT OF CONTROL'</b> warning banner. "
        "The operator must immediately pause machining and summon the Line Quality Inspector:",
        body_style
    ))

    rules_data = [
        [Paragraph("Alarm Rule", table_cell_header), Paragraph("Condition Triggered", table_cell_header), Paragraph("Probable Root Cause", table_cell_header), Paragraph("Immediate Action", table_cell_header)],
        [Paragraph("Rule 1: Extreme Outlier", table_cell_bold), Paragraph("1 point beyond 3&sigma; Control Limit (UCL / LCL)", table_cell), Paragraph("Broken insert, swarf chip on gauge anvil, part clamped crooked.", table_cell), Paragraph("Inspect tool immediately. Quarantine last 5 parts.", table_cell)],
        [Paragraph("Rule 2: Zone A Shift", table_cell_bold), Paragraph("2 out of 3 consecutive points in Zone A (> 2&sigma;)", table_cell), Paragraph("Tooling thermal expansion, material hardness variation.", table_cell), Paragraph("Adjust CNC wear offset by &Delta; dimension.", table_cell)],
        [Paragraph("Rule 3: Zone B Run", table_cell_bold), Paragraph("4 out of 5 consecutive points in Zone B (> 1&sigma;)", table_cell), Paragraph("Steady tool wear, coolant temperature drift.", table_cell), Paragraph("Check coolant concentration and temperature.", table_cell)],
        [Paragraph("Rule 4: Centerline Bias", table_cell_bold), Paragraph("8 or 9 consecutive points on one side of Centerline", table_cell), Paragraph("Machine zero shift, operator technique variation.", table_cell), Paragraph("Re-zero pneumatic air gauge master.", table_cell)],
        [Paragraph("Rule 5: Continuous Trend", table_cell_bold), Paragraph("6 consecutive points continuously rising or falling", table_cell), Paragraph("Progressive tool flank wear, spindle heating.", table_cell), Paragraph("Perform tool index or insert changeover.", table_cell)]
    ]
    t_rules = Table(rules_data, colWidths=[100, 135, 132, 120])
    t_rules.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1E293B")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 3.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3.5),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_rules)
    story.append(Spacer(1, 6))

    story.append(create_callout_box(
        "MANDATORY Cpk PRODUCTION THRESHOLDS",
        "• <b>Cpk ≥ 1.67:</b> World-class capability. Standard 100% inspection may be reduced to sampling with QA approval.<br/>"
        "• <b>1.33 ≤ Cpk &lt; 1.67:</b> Acceptable process capability. 100% inspection continues on station.<br/>"
        "• <b>1.00 ≤ Cpk &lt; 1.33:</b> Marginally capable. 100% sorting mandatory. Tooling inspection scheduled.<br/>"
        "• <b>Cpk &lt; 1.00:</b> INCAPABLE PROCESS. Production must be halted immediately for tooling overhaul.",
        "critical"
    ))

    # =========================================================================
    # SECTION 6: HISTORICAL DATA & AUDIT EXPORTS
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 6: HISTORICAL RECORDS, SHIFT FILTERING & AUDIT EXPORT", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E11D48"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "All inspection readings captured by `CHERRY_SPC.py` are committed to the local ACID-compliant SQLite relational database (`production_data.db`). "
        "The <b>History & Reports</b> module allows quality personnel to analyze past production lots, apply multi-parameter filters, and generate customer certificates.",
        body_style
    ))
    story.append(Paragraph(
        "<b>6.1 Multi-Dimensional Filtering Options:</b><br/>"
        "• <b>Date Range:</b> Select Start Date and End Date using interactive calendar controls.<br/>"
        "• <b>Shift Scope:</b> Filter specifically by Shift 1, Shift 2, Shift 3, or Full 24H Day.<br/>"
        "• <b>Component ID & Machine ID:</b> Isolate readings from a specific CNC machine or component batch.<br/>"
        "• <b>Inspection Status:</b> Filter exclusively for ACCEPTED, REJECTED, or REWORK parts.",
        body_style
    ))
    story.append(Paragraph(
        "<b>6.2 Audit Export Functions:</b><br/>"
        "1. <b>Export to Excel (.xlsx):</b> Generates complete formatted spreadsheet with per-reading timestamps, actuals, tolerances, deviations, and summary statistics.<br/>"
        "2. <b>Export to CSV (.csv):</b> Exports raw comma-separated records for ingestion into corporate ERP / MES systems.<br/>"
        "3. <b>Generate Inspection Certificate (PDF):</b> Produces customer-ready Quality Inspection Certificate bearing company logo, drawing specifications, Cp/Cpk ratings, and QA sign-off block.",
        body_style
    ))

    # =========================================================================
    # SECTION 7: SHIFT SCHEDULES & IDLE MONITORING
    # =========================================================================
    story.append(Spacer(1, 10))
    story.append(Paragraph("SECTION 7: SHIFT SCHEDULES, SCHEDULED BREAKS & IDLE MONITORING", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E11D48"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The CHERRY_SPC system integrates shift-aware productivity tracking to monitor machine utilization without penalizing planned downtime:",
        body_style
    ))

    shift_data = [
        [Paragraph("Feature Module", table_cell_header), Paragraph("Configuration Details", table_cell_header), Paragraph("System Logic & Inactivity Enforcement", table_cell_header)],
        [Paragraph("Shift Presets", table_cell_bold), Paragraph("1 Shift (General), 2 Shifts (12h), or 3 Shifts (8h)", table_cell), Paragraph("Clicking preset loads draft preview; commits to memory only when <b>'Save Shift Timings'</b> is pressed.", table_cell)],
        [Paragraph("Scheduled Breaks", table_cell_bold), Paragraph("Tea (15m), Lunch (45m), Dinner (45m)", table_cell), Paragraph("Inactivity during scheduled breaks is <b>100% excluded</b> from station idle alarms and downtime statistics.", table_cell)],
        [Paragraph("Station Idle Limit", table_cell_bold), Paragraph("Configurable per Air Gauge & Channel (1m–30m, default: 5m)", table_cell), Paragraph("When elapsed time since last inspection exceeds threshold during active shift, station turns <b>INACTIVE</b>.", table_cell)],
        [Paragraph("Non-Operational Reasons", table_cell_bold), Paragraph("No Production, Service, or Others (with custom note)", table_cell), Paragraph("Allows operator to flag planned machine maintenance. Pauses idle timer without triggering false alarms.", table_cell)]
    ]
    t_shift = Table(shift_data, colWidths=[110, 160, 217])
    t_shift.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_shift)
    story.append(Spacer(1, 6))

    story.append(create_callout_box(
        "IDLE TIME LOGGING ACCURACY",
        "If a machine is stopped for tool change, maintenance, or material shortage, the operator or supervisor must toggle "
        "the channel to <b>'Non-Operational'</b> and select the appropriate reason. This preserves accurate OEE and SPC trend validity.",
        "info"
    ))

    # =========================================================================
    # SECTION 8: TROUBLESHOOTING & PREVENTIVE MAINTENANCE
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 8: PREVENTIVE MAINTENANCE & TROUBLESHOOTING MATRIX", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#E11D48"), spaceBefore=2, spaceAfter=8))

    trouble_data = [
        [Paragraph("Fault Symptom", table_cell_header), Paragraph("Probable Root Cause", table_cell_header), Paragraph("Corrective Action & Resolution Procedure", table_cell_header)],
        [
            Paragraph("COM Port Not Visible in Dropdown", table_cell_bold),
            Paragraph("1. USB cable disconnected.<br/>2. CP2102 driver uninstalled.<br/>3. Port occupied by another app.", table_cell),
            Paragraph("1. Re-plug USB cable firmly into workstation.<br/>2. Verify Silicon Labs CP210x driver in Windows Device Manager.<br/>3. Close any Arduino IDE or terminal using the port. Click 'Refresh Ports'.", table_cell)
        ],
        [
            Paragraph("Status 'CONNECTED' but No Data Streams", table_cell_bold),
            Paragraph("1. Master state is IDLE.<br/>2. ESP32 Slave is offline.<br/>3. Wi-Fi SSID mismatch.", table_cell),
            Paragraph("1. Send 'START' command via serial or restart application.<br/>2. Verify Slave power LED and 4G dongle Wi-Fi.<br/>3. Verify Master RSSI is > 0 dBm. Check Master Serial Monitor for 'PONG'.", table_cell)
        ],
        [
            Paragraph("Master Emits Continuous 'NACK' Logs", table_cell_bold),
            Paragraph("1. Corrupted telegram frame.<br/>2. Checksum8 mismatch.<br/>3. UART baud rate mismatch.", table_cell),
            Paragraph("1. Inspect Arduino UART grounding wire. Ensure common GND between Arduino and Slave ESP32.<br/>2. Check Arduino baud is set to exactly 9600 baud 8N1.<br/>3. Slave auto-retries without data loss.", table_cell)
        ],
        [
            Paragraph("Air Gauge Reading Inconsistent (±0.005mm Drift)", table_cell_bold),
            Paragraph("1. Moisture / oil in air supply.<br/>2. Unstable air line pressure.<br/>3. Dirty gauge plug nozzles.", table_cell),
            Paragraph("1. Drain pneumatic water separator bowl. Verify compressed air dryer.<br/>2. Ensure line pressure is stable at 5.5 bar.<br/>3. Clean plug nozzles with ultrasonic cleaner or soft brush and solvent.", table_cell)
        ],
        [
            Paragraph("Admin Password Forgotten / Locked", table_cell_bold),
            Paragraph("Operator or admin forgot credentials.", table_cell),
            Paragraph("Click 'Forgot Password?'. Request authorized Cherry Service ID (CHERRY-SVC-001 to 010) and service key from technical support. Reset password without losing database history.", table_cell)
        ],
        [
            Paragraph("Database Size Warning (> 500 MB)", table_cell_bold),
            Paragraph("Long accumulation of historical production inspection data.", table_cell),
            Paragraph("Go to <b>Settings → Database Maintenance</b>. Click <b>'Archive & Vacuum'</b>. Export prior year data to historical backup drive. VACUUM reclaims unused disk space.", table_cell)
        ]
    ]
    t_trouble = Table(trouble_data, colWidths=[120, 140, 227])
    t_trouble.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_trouble)
    story.append(Spacer(1, 10))

    story.append(Paragraph("8.2 Weekly & Monthly Preventive Maintenance Checklist", h2_style))
    maint_data = [
        [Paragraph("Frequency", table_cell_header), Paragraph("Inspection Task", table_cell_header), Paragraph("Standard Specification", table_cell_header), Paragraph("Sign-Off", table_cell_header)],
        [Paragraph("DAILY", table_cell_bold), Paragraph("Air filter water trap drain", table_cell), Paragraph("Zero water / oil droplets in air line", table_cell), Paragraph("Operator", table_cell)],
        [Paragraph("DAILY", table_cell_bold), Paragraph("Dual-point Master Ring zero/span check", table_cell), Paragraph("Within ±0.001 mm of nominal master", table_cell), Paragraph("Operator", table_cell)],
        [Paragraph("WEEKLY", table_cell_bold), Paragraph("USB cable and connector inspection", table_cell), Paragraph("No physical strain, tight port fit", table_cell), Paragraph("Technician", table_cell)],
        [Paragraph("WEEKLY", table_cell_bold), Paragraph("SQLite database automated integrity check", table_cell), Paragraph("PRAGMA integrity_check = 'ok'", table_cell), Paragraph("QA Engineer", table_cell)],
        [Paragraph("MONTHLY", table_cell_bold), Paragraph("Full Master Ring calibration against NABL standards", table_cell), Paragraph("Calibration certificate valid within date", table_cell), Paragraph("Metrology Lead", table_cell)],
        [Paragraph("MONTHLY", table_cell_bold), Paragraph("Complete production database backup to external drive", table_cell), Paragraph("Verified non-corrupt backup image", table_cell), Paragraph("Plant Admin", table_cell)]
    ]
    t_maint = Table(maint_data, colWidths=[65, 175, 167, 80])
    t_maint.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1E293B")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 3.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3.5),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_maint)
    story.append(Spacer(1, 20))

    # Formal Sign-off Block
    sign_data = [
        [Paragraph("<b>Prepared By:</b>", table_cell_bold), Paragraph("<b>Reviewed By:</b>", table_cell_bold), Paragraph("<b>Approved By:</b>", table_cell_bold)],
        [Spacer(1, 25), Spacer(1, 25), Spacer(1, 25)],
        [Paragraph("QA Metrology Engineer<br/>Cherry Precision Products", table_cell), Paragraph("Quality Assurance Lead<br/>Cherry Precision Products", table_cell), Paragraph("Head of Plant Operations / Director<br/>Cherry Precision Products", table_cell)],
        [Paragraph("Date: 21-Nov-2026", body_style), Paragraph("Date: 21-Nov-2026", body_style), Paragraph("Date: 21-Nov-2026", body_style)]
    ]
    t_sign = Table(sign_data, colWidths=[162, 162, 163])
    t_sign.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#CBD5E1")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_sign)

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"SOP PDF successfully generated at: {output_path}")

if __name__ == '__main__':
    out_file = r"d:\cherry_spc_project\CHERRY_SPC\CHERRY_SPC_SOP.pdf"
    build_sop_pdf(out_file)
