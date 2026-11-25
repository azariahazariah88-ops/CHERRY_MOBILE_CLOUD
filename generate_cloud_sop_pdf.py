"""
Generate Comprehensive Standard Operating Procedure (SOP) PDF for
CHERRY SPC CLOUD ECOSYSTEM (PC Cloud Workstation & Mobile Cloud App)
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

class CloudNumberedCanvas(canvas.Canvas):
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
            # Decorative double border on cover page
            self.saveState()
            self.setStrokeColor(colors.HexColor("#0284C7"))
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
        self.drawString(185, 802, "|  SOP: PC CLOUD WORKSTATION & MOBILE CLOUD SYSTEM")
        self.drawRightString(541, 802, "SOP-QC-CLOUD-002  ·  REV 3.0")

        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.6)
        self.line(54, 794, 541, 794)

        # Footer
        self.line(54, 44, 541, 44)
        self.setFont("Helvetica-Bold", 7)
        self.setFillColor(colors.HexColor("#0284C7"))
        self.drawString(54, 32, "ENTERPRISE CLOUD SPC")
        self.setFont("Helvetica", 7)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(160, 32, "·  Quality Metrology & Cloud Infrastructure Division  ·  Internal Operations")
        self.drawRightString(541, 32, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def create_callout_box(title, text, kind="info", width=487):
    palette = {
        "info": {"bg": "#F0F9FF", "border": "#0284C7", "title_color": "#0369A1", "tag": "CLOUD ARCHITECTURE NOTE"},
        "warn": {"bg": "#FFFBEB", "border": "#D97706", "title_color": "#B45309", "tag": "OPERATIONAL COMPLIANCE"},
        "critical": {"bg": "#FEF2F2", "border": "#DC2626", "title_color": "#991B1B", "tag": "SECURITY & ACCESS CONTROL"},
        "success": {"bg": "#ECFDF5", "border": "#059669", "title_color": "#047857", "tag": "BEST PRACTICE VERIFIED"}
    }
    cfg = palette.get(kind, palette["info"])
    t_style = ParagraphStyle('CTitle', fontName='Helvetica-Bold', fontSize=8.5, leading=11, textColor=colors.HexColor(cfg["title_color"]))
    b_style = ParagraphStyle('CBody', fontName='Helvetica', fontSize=8, leading=11.5, textColor=colors.HexColor("#1E293B"))
    
    cell_content = [Paragraph(f"<b>[{cfg['tag']}]</b> &nbsp; {title}", t_style), Spacer(1, 3), Paragraph(text, b_style)]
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


def build_cloud_sop_pdf(output_path):
    doc = SimpleDocTemplate(output_path, pagesize=A4, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)

    # Styles
    title_style = ParagraphStyle('CoverTitle', fontName='Helvetica-Bold', fontSize=22, leading=26, textColor=colors.HexColor("#0F172A"), alignment=1)
    subtitle_style = ParagraphStyle('CoverSubtitle', fontName='Helvetica', fontSize=11.5, leading=15, textColor=colors.HexColor("#0284C7"), alignment=1)
    h1_style = ParagraphStyle('H1', fontName='Helvetica-Bold', fontSize=12.5, leading=16, textColor=colors.HexColor("#0F172A"), spaceBefore=14, spaceAfter=6, keepWithNext=True)
    h2_style = ParagraphStyle('H2', fontName='Helvetica-Bold', fontSize=10, leading=13.5, textColor=colors.HexColor("#1E293B"), spaceBefore=10, spaceAfter=4, keepWithNext=True)
    body_style = ParagraphStyle('BodyDark', fontName='Helvetica', fontSize=8.5, leading=12, textColor=colors.HexColor("#334155"), spaceAfter=5)
    body_bold = ParagraphStyle('BodyBold', fontName='Helvetica-Bold', fontSize=8.5, leading=12, textColor=colors.HexColor("#0F172A"))
    code_style = ParagraphStyle('Code', fontName='Courier', fontSize=7.5, leading=10, textColor=colors.HexColor("#0F172A"))
    table_cell = ParagraphStyle('TC', fontName='Helvetica', fontSize=7.5, leading=10.5, textColor=colors.HexColor("#1E293B"))
    table_cell_bold = ParagraphStyle('TCB', fontName='Helvetica-Bold', fontSize=7.5, leading=10.5, textColor=colors.HexColor("#0F172A"))
    table_cell_header = ParagraphStyle('TCH', fontName='Helvetica-Bold', fontSize=8, leading=11, textColor=colors.white)

    story = []

    # =========================================================================
    # COVER PAGE
    # =========================================================================
    story.append(Spacer(1, 40))

    logo_path = r"d:\cherry_spc_project\CHERRY_SPC\settings\cherry_full_logo.png"
    if os.path.exists(logo_path):
        try:
            story.append(Image(logo_path, width=220, height=65))
            story.append(Spacer(1, 18))
        except Exception:
            pass

    story.append(Paragraph("STANDARD OPERATING PROCEDURE", title_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph("CHERRY SPC CLOUD PLATFORM: PC WORKSTATION & MOBILE FLEET SYSTEM", subtitle_style))
    story.append(Spacer(1, 14))

    badge_data = [[
        Paragraph("<b>DOCUMENT NO:</b> SOP-QC-CLOUD-002", body_style),
        Paragraph("<b>EFFECTIVE DATE:</b> 21-NOV-2026", body_style),
        Paragraph("<b>REVISION LEVEL:</b> v3.0 (Enterprise)", body_style)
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
    story.append(Spacer(1, 20))

    meta_rows = [
        [Paragraph("Target Software Ecosystem", table_cell_bold), Paragraph("<b>PC Cloud Workstation</b> (Desktop Web App) & <b>Mobile Cloud</b> (Android Native APK)", table_cell)],
        [Paragraph("Cloud Database Architecture", table_cell_bold), Paragraph("Google Firebase Realtime Database (REST HTTPS / WebSocket JSON Pipeline)", table_cell)],
        [Paragraph("Hardware Ingestion Source", table_cell_bold), Paragraph("ESP32 Dual-Core Hybrid Slave Gateway (Core 0 Background HTTPS Upload)", table_cell)],
        [Paragraph("Quality Standards Compliance", table_cell_bold), Paragraph("ISO 9001:2015 Clause 9.1 (Monitoring & Measurement), IATF 16949 Metrology Standards", table_cell)],
        [Paragraph("Authorized Target Roles", table_cell_bold), Paragraph("Plant General Managers, Quality Heads, Metrology Engineers, Shift Supervisors, Remote Operators", table_cell)],
        [Paragraph("Document Approval", table_cell_bold), Paragraph("Director of Quality Engineering · Cherry Precision Products Pvt Ltd", table_cell)],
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
    story.append(Spacer(1, 20))

    story.append(create_callout_box(
        "OPERATIONAL SCOPE & PURPOSE",
        "This Standard Operating Procedure defines the end-to-end operational standards, configuration governance, "
        "live fleet monitoring, and troubleshooting protocols for both the <b>PC Cloud Desktop Workstation</b> and the "
        "<b>Mobile Cloud Application</b>. It establishes clear distinction between desktop management functions and handheld mobile monitoring.",
        "info"
    ))
    story.append(Spacer(1, 25))

    toc_title = ParagraphStyle('TOCTitle', fontName='Helvetica-Bold', fontSize=9.5, textColor=colors.HexColor("#0F172A"))
    toc_data = [
        [Paragraph("<b>SECTION 1:</b> Cloud Data Pipeline & Real-Time Sync Architecture", toc_title), Paragraph("Page 2", body_style)],
        [Paragraph("<b>SECTION 2:</b> PC Cloud Workstation: Dashboard & Live Fleet Monitoring", toc_title), Paragraph("Page 2", body_style)],
        [Paragraph("<b>SECTION 3:</b> PC Cloud: Plant Masters, Tolerance Limits & SPC Analysis", toc_title), Paragraph("Page 3", body_style)],
        [Paragraph("<b>SECTION 4:</b> PC Cloud: Shift Scheduling, Scheduled Breaks & Inactivity Governance", toc_title), Paragraph("Page 3", body_style)],
        [Paragraph("<b>SECTION 5:</b> Mobile Cloud Application: Handheld Monitoring & Native Push Alerts", toc_title), Paragraph("Page 4", body_style)],
        [Paragraph("<b>SECTION 6:</b> Mobile Cloud: Security, Onboarding & Technician Password Reset", toc_title), Paragraph("Page 5", body_style)],
        [Paragraph("<b>SECTION 7:</b> Exclusive Features Matrix: PC Cloud vs. Mobile Cloud", toc_title), Paragraph("Page 6", body_style)],
        [Paragraph("<b>SECTION 8:</b> Network Resilience, Troubleshooting & Executive Sign-Off", toc_title), Paragraph("Page 7", body_style)],
    ]
    t_toc = Table(toc_data, colWidths=[400, 87])
    t_toc.setStyle(TableStyle([
        ('LINEBELOW', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('TOPPADDING', (0,0), (-1,-1), 3.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3.5),
    ]))
    story.append(t_toc)

    # =========================================================================
    # SECTION 1: CLOUD DATA PIPELINE & REALTIME SYNC
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 1: CLOUD DATA PIPELINE & REAL-TIME SYNC ARCHITECTURE", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The Cherry SPC Cloud platform operates on an event-driven, bidirectional synchronization model "
        "powered by Google Firebase Realtime Database. Measurements captured on shopfloor machine gauges stream instantly "
        "to both PC management control rooms and remote mobile devices worldwide:",
        body_style
    ))

    pipe_rows = [
        [Paragraph("Pipeline Stage", table_cell_header), Paragraph("Protocol / Endpoint", table_cell_header), Paragraph("Payload Format", table_cell_header), Paragraph("Latency", table_cell_header), Paragraph("Operational Function", table_cell_header)],
        [Paragraph("1. Gauge Capture", table_cell_bold), Paragraph("UART2 RX=16 TX=17 @ 9600", table_cell), Paragraph("59-byte fixed ASCII (*...#)", code_style), Paragraph("< 10 ms", table_cell), Paragraph("Air gauge transmits raw dimensional reading", table_cell)],
        [Paragraph("2. Slave Buffer", table_cell_bold), Paragraph("ESP32 LittleFS Flash", table_cell), Paragraph("Chunked queues /q_X.txt", code_style), Paragraph("< 5 ms", table_cell), Paragraph("Stores up to 20,000 readings; zero data loss", table_cell)],
        [Paragraph("3. Cloud Upload", table_cell_bold), Paragraph("HTTPS REST (Core 0 FreeRTOS)", table_cell), Paragraph("RFC 8259 Compliant JSON", code_style), Paragraph("150–400 ms", table_cell), Paragraph("Background upload never blocks local UART/TCP", table_cell)],
        [Paragraph("4. History Log", table_cell_bold), Paragraph("POST /measurements.json", table_cell), Paragraph("Indexed chronological record", code_style), Paragraph("Instant", table_cell), Paragraph("Permanent audit repository for all inspections", table_cell)],
        [Paragraph("5. Live Gauge", table_cell_bold), Paragraph("PUT /latest_reading.json", table_cell), Paragraph("Single current reading object", code_style), Paragraph("Instant", table_cell), Paragraph("Powers real-time dial gauges on mobile & PC", table_cell)],
        [Paragraph("6. Instant Alert", table_cell_bold), Paragraph("PUT /live_alert.json", table_cell), Paragraph("Reject/Rework alert telemetry", code_style), Paragraph("< 200 ms", table_cell), Paragraph("Triggers push alarms on mobile supervisor phones", table_cell)],
        [Paragraph("7. Config Sync", table_cell_bold), Paragraph("REST /cherry_spc_config", table_cell), Paragraph("Shifts, Breaks, Idle, Masters", code_style), Paragraph("Bidirectional", table_cell), Paragraph("PC settings sync automatically to Mobile Cloud", table_cell)]
    ]
    t_pipe = Table(pipe_rows, colWidths=[75, 115, 120, 52, 125])
    t_pipe.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 3.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3.5),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_pipe)
    story.append(Spacer(1, 8))

    story.append(create_callout_box(
        "RFC 8259 COMPLIANT JSON SERIALIZATION",
        "Leading zeroes in strings (e.g. <code>'026.0307'</code>) violate standard JSON numerical parsers. "
        "The ESP32 firmware dual-formats the payload: providing <code>reading_str: '026.0307'</code> for verbatim metrological precision "
        "and <code>reading_val: 26.0307</code> as a IEEE 754 float for mathematical charting engines. This guarantees 100% crash-proof parsing across all platforms.",
        "success"
    ))

    # =========================================================================
    # SECTION 2: PC CLOUD WORKSTATION (DASHBOARD & MONITORING)
    # =========================================================================
    story.append(Spacer(1, 8))
    story.append(Paragraph("SECTION 2: PC CLOUD WORKSTATION: DASHBOARD & FLEET MONITORING", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The <b>PC Cloud Workstation</b> (<code>pc_cloud/index.html</code>) is an enterprise desktop portal "
        "optimized for high-density multi-station monitoring in Quality Control command centers and plant management offices.",
        body_style
    ))
    story.append(Paragraph(
        "<b>2.1 Executive Fleet Overview:</b><br/>"
        "• <b>Live Yield Banner:</b> Real-time counters showing Total Parts Inspected, Accepted (Green), Rejected (Red), Rework (Yellow), and Overall Yield % across the plant.<br/>"
        "• <b>Active Machine Cards:</b> Visual telemetry cards for every connected CNC station (AG-01, AG-02...), displaying live dimensional reading, tolerance bar, and process status.<br/>"
        "• <b>Color-Coded Station Badges:</b> Stations dynamically indicate <b>Active</b>, <b>Inactive</b>, <b>On Break</b>, <b>Off-Shift</b>, or <b>Non-Operational</b>.",
        body_style
    ))
    story.append(Paragraph(
        "<b>2.2 Real-Time Inspection Feed:</b><br/>"
        "Continuously streams every part inspected across all stations in chronological sequence. "
        "Each card displays timestamp, machine ID, component name, dimension measured, tolerance deviation, and grading badge.",
        body_style
    ))

    # =========================================================================
    # SECTION 3: PC CLOUD (MASTERS, TOLERANCES & SPC)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 3: PC CLOUD: PLANT MASTERS, TOLERANCE LIMITS & SPC", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "Quality Managers govern factory-wide engineering limits and metrological setups directly from the "
        "<b>Settings & Plant Masters</b> tab in the PC Cloud Workstation:",
        body_style
    ))

    pc_feat = [
        [Paragraph("Management Module", table_cell_header), Paragraph("Key Features & Controls", table_cell_header), Paragraph("Operational Impact & Cloud Synchronization", table_cell_header)],
        [Paragraph("Component Settings", table_cell_bold), Paragraph("Nominal Drawing Dimension, Upper Spec Limit (USL), Lower Spec Limit (LSL), Warning Offsets", table_cell), Paragraph("Governs grading thresholds. Updating a limit in PC Cloud automatically pushes to all mobile devices.", table_cell)],
        [Paragraph("Machine Master", table_cell_bold), Paragraph("CNC Machine Codes (CNC-01, CNC-02...), Bay Allocation, Line Mapping", table_cell), Paragraph("Identifies production sources. Drives root-cause machine sorting in historical SPC analysis.", table_cell)],
        [Paragraph("Operator Master", table_cell_bold), Paragraph("Operator Badge ID, Full Name, Department, Shift Allocation", table_cell), Paragraph("Enables operator performance tracking and dimensional consistency audits.", table_cell)],
        [Paragraph("Interactive SPC Suite", table_cell_bold), Paragraph("X-bar & R Charts, Frequency Distribution Histogram, Gaussian Normal Curve Overlay", table_cell), Paragraph("Interactive pan/zoom modal. Computes Mean, 3&sigma; limits, UCL/LCL, Cp, Cpk, Pp, Ppk in real-time.", table_cell)],
        [Paragraph("Western Electric Rules", table_cell_bold), Paragraph("Instant detection of Zone A/B shifts, centerline bias, and continuous trends", table_cell), Paragraph("Alerts Quality Engineers to progressive tool wear or thermal drift before scrap occurs.", table_cell)]
    ]
    t_pc = Table(pc_feat, colWidths=[110, 160, 217])
    t_pc.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_pc)
    story.append(Spacer(1, 8))

    # =========================================================================
    # SECTION 4: PC CLOUD (SHIFTS, BREAKS & INACTIVITY)
    # =========================================================================
    story.append(Paragraph("SECTION 4: PC CLOUD: SHIFT SCHEDULING & INACTIVITY GOVERNANCE", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "<b>4.1 Shift Scheduling (Draft Preview & Commit):</b><br/>"
        "• Supports <b>1 Shift (General)</b>, <b>2 Shifts (12h)</b>, and <b>3 Shifts (8h)</b> presets.<br/>"
        "• <i>Safety Design:</i> Clicking a shift preset updates the preview screen only (draft mode). "
        "Settings commit to system memory and cloud sync <b>only when the user clicks 'Save Shift Timings to Cloud'</b>.<br/>"
        "• Stations operating outside configured shift hours automatically transition to <b>'Off-Shift'</b> status with timers paused.",
        body_style
    ))
    story.append(Paragraph(
        "<b>4.2 Scheduled Breaks Exclusion:</b><br/>"
        "• Quality Admins configure scheduled break windows (e.g. Lunch 13:00–13:45, Morning Tea 10:15–10:30).<br/>"
        "• During scheduled break windows, stations display <b>'On Break (Break Name)'</b>. Inactivity during breaks is "
        "<b>strictly excluded from station idle timers</b>, preventing false alarms and preserving true machine OEE.",
        body_style
    ))
    story.append(Paragraph(
        "<b>4.3 Station Limits & Non-Operational Status:</b><br/>"
        "• Individual idle thresholds can be tailored per station (1m to 30m, default: 5m).<br/>"
        "• When machine maintenance or tooling changeover occurs, operators toggle the station to <b>'Non-Operational'</b>.<br/>"
        "• Reason options are strictly standardized to: <b>1. No Production</b>, <b>2. Service</b>, <b>3. Others</b> (with mandatory custom note field).",
        body_style
    ))

    # =========================================================================
    # SECTION 5: MOBILE CLOUD APPLICATION
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 5: MOBILE CLOUD APPLICATION: HANDHELD MONITORING", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The <b>Mobile Cloud Application</b> (Android APK / <code>mobile_cloud/</code>) delivers handheld "
        "factory visibility to Quality Engineers, Supervisors, and Plant Directors anywhere in the world:",
        body_style
    ))

    mob_feat = [
        [Paragraph("Mobile Feature", table_cell_header), Paragraph("Technical Implementation", table_cell_header), Paragraph("Operational Benefit & Practical Use", table_cell_header)],
        [Paragraph("Live Gauge Dial", table_cell_bold), Paragraph("Interactive SVG needle gauge dial with colored green/yellow/red tolerance arcs", table_cell), Paragraph("Provides immediate visual feedback to shopfloor inspectors on part centering.", table_cell)],
        [Paragraph("Android Background Service", table_cell_bold), Paragraph("PlantMonitorService.java (Foreground Service with persistent notification)", table_cell), Paragraph("Maintains 24/7 background socket connection even when the phone screen is locked.", table_cell)],
        [Paragraph("Audible & Haptic Alarms", table_cell_bold), Paragraph("Custom sound chime + distinct vibration pattern on REJECTED or REWORK", table_cell), Paragraph("Alerts supervisors instantly across noisy factory environments when scrap is produced.", table_cell)],
        [Paragraph("Station Detail Drill-Down", table_cell_bold), Paragraph("Deep-dive screen with sub-second trend charts and component history", table_cell), Paragraph("Allows quality technicians to audit individual CNC spindles right at the machine side.", table_cell)],
        [Paragraph("Auto-Boot Receiver", table_cell_bold), Paragraph("BootReceiver.java with RECEIVE_BOOT_COMPLETED intent", table_cell), Paragraph("Automatically starts monitoring service when phone reboots; zero manual setup required.", table_cell)],
        [Paragraph("Shift Production Reports", table_cell_bold), Paragraph("Shift-filtered KPI summary cards with acceptance rate %, scrap %, and CSV export", table_cell), Paragraph("Enables plant managers to review daily shift yield during production handover meetings.", table_cell)]
    ]
    t_mob = Table(mob_feat, colWidths=[110, 160, 217])
    t_mob.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_mob)
    story.append(Spacer(1, 10))

    story.append(create_callout_box(
        "ANDROID BATTERY OPTIMIZATION EXEMPTION",
        "To ensure uninterrupted 24/7 scrap alarms on Android devices, users must set Battery Optimization for <b>Cherry SPC</b> "
        "to <b>'Unrestricted'</b> in Android Settings. This prevents Android OS Doze mode from sleeping the background monitor service.",
        "warn"
    ))

    # =========================================================================
    # SECTION 6: MOBILE CLOUD SECURITY & RECOVERY
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 6: SECURITY, ONBOARDING & TECHNICIAN RECOVERY", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "<b>6.1 Four-Step Registration Wizard:</b><br/>"
        "New installations guide the user through a structured onboarding sequence:<br/>"
        "• <b>Step 1 (Cherry Verification):</b> Verifies master Cherry factory credentials.<br/>"
        "• <b>Step 2 (Organization Details):</b> Enters company name, plant location, and unit codes.<br/>"
        "• <b>Step 3 (Account Credentials):</b> Defines the administrator Email ID and initial password.<br/>"
        "• <b>Step 4 (Role Assignment):</b> Establishes Administrator or Restricted User privilege.",
        body_style
    ))
    story.append(Paragraph(
        "<b>6.2 Role-Based Access Control (RBAC):</b><br/>"
        "• <b>Admin Role:</b> Unrestricted control over tolerance limits, machine masters, shift schedules, and mobile access whitelist.<br/>"
        "• <b>User Role:</b> Restricted to inspection feeds, live gauge monitoring, and idle status viewing. Settings modifications are strictly locked.",
        body_style
    ))
    story.append(Paragraph(
        "<b>6.3 Technician Authorization for Password Reset:</b><br/>"
        "To prevent unauthorized plant access while providing rapid recovery for forgotten credentials, "
        "the Mobile Cloud app implements a two-stage technician authorization protocol matching the desktop system:",
        body_style
    ))

    tech_table = [
        [Paragraph("Technician Service ID", table_cell_header), Paragraph("Service Password", table_cell_header), Paragraph("Authorization Scope", table_cell_header)],
        [Paragraph("CHERRY-SVC-001 to CHERRY-SVC-005", table_cell_bold), Paragraph("Svc@Cherry#579, Svc@Cherry#938, Svc@Cherry#427...", code_style), Paragraph("Accredited Cherry Precision field service representatives (Tier 1 Support)", table_cell)],
        [Paragraph("CHERRY-SVC-006 to CHERRY-SVC-010", table_cell_bold), Paragraph("Svc@Cherry#624, Svc@Cherry#813, Svc@Cherry#722...", code_style), Paragraph("Senior metrology application specialists (Tier 2 Support)", table_cell)],
        [Paragraph("cherryservice", table_cell_bold), Paragraph("cherry@service", code_style), Paragraph("Emergency factory master override credentials", table_cell)]
    ]
    t_tech = Table(tech_table, colWidths=[140, 160, 187])
    t_tech.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_tech)
    story.append(Spacer(1, 8))

    story.append(Paragraph(
        "<b>Reset Procedure:</b><br/>"
        "1. Click <b>'Forgot Password?'</b> positioned directly below the password input field.<br/>"
        "2. The system displays the professional <b>Technical Service Verification</b> card.<br/>"
        "3. Enter an authorized Cherry Service ID and Service Password.<br/>"
        "4. Upon verification, the system unlocks Stage 2: enter the registered Email ID and new password (min. 4 characters).<br/>"
        "5. The system computes the SHA-256 password hash, updates local storage, and syncs directly to Firebase Cloud.",
        body_style
    ))

    # =========================================================================
    # SECTION 7: EXCLUSIVE FEATURES MATRIX
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 7: EXCLUSIVE FEATURES MATRIX: PC CLOUD VS. MOBILE CLOUD", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The following matrix outlines the dedicated division of capabilities between the desktop control portal and the mobile field app:",
        body_style
    ))

    comp_data = [
        [Paragraph("Capability / Functional Module", table_cell_header), Paragraph("PC Cloud Workstation", table_cell_header), Paragraph("Mobile Cloud Application", table_cell_header), Paragraph("Architectural Justification", table_cell_header)],
        [
            Paragraph("Form Factor & Optimization", table_cell_bold),
            Paragraph("Multi-Monitor Desktop Display (1080p / 4K UHD)", table_cell),
            Paragraph("Handheld Touch Interface (Android Phones & Tablets)", table_cell),
            Paragraph("PC for comprehensive plant oversight; Mobile for machine-side mobility.", table_cell)
        ],
        [
            Paragraph("Alerts & Notification Engine", table_cell_bold),
            Paragraph("In-App Alerts Drawer + Audio Chime", table_cell),
            Paragraph("<b>Native 24/7 Background Push Service + Haptic Vibe</b>", table_cell_bold),
            Paragraph("Mobile alerts supervisors even when away from desk or on the move.", table_cell)
        ],
        [
            Paragraph("Live Measurement Visualization", table_cell_bold),
            Paragraph("Multi-station live cards with sparklines & drift arrows", table_cell),
            Paragraph("<b>Analog-style SVG Live Gauge Dial</b> with colored arcs", table_cell_bold),
            Paragraph("Mobile dial provides instantaneous part centering feedback to operators.", table_cell)
        ],
        [
            Paragraph("Statistical Process Control (SPC)", table_cell_bold),
            Paragraph("<b>Interactive SPC Chart Expand Modal</b> with Gaussian curve", table_cell_bold),
            Paragraph("Summary Cpk cards & touch-scroll trend charts", table_cell),
            Paragraph("PC workstation handles deep mathematical root-cause investigation.", table_cell)
        ],
        [
            Paragraph("Plant Master Configuration", table_cell_bold),
            Paragraph("<b>Full CRUD Management</b> for Machines, Parts & Tolerances", table_cell_bold),
            Paragraph("View-only access for operators; Admin mobile whitelist", table_cell),
            Paragraph("Prevents unauthorized modification of master drawings on mobile devices.", table_cell)
        ],
        [
            Paragraph("Shift & Break Governance", table_cell_bold),
            Paragraph("<b>Draft Preset Preview & Commit</b> with break exclusions", table_cell_bold),
            Paragraph("Automated synchronization from Cloud configuration", table_cell),
            Paragraph("Ensures centralized factory-wide shift scheduling from plant QA office.", table_cell)
        ],
        [
            Paragraph("Station Inactivity Tracking", table_cell_bold),
            Paragraph("<b>Complete Inactive Data Log Table</b> with custom notes", table_cell_bold),
            Paragraph("Live station status pills (Active, On Break, Off-Shift)", table_cell),
            Paragraph("PC maintains detailed downtime audit trail for Lean OEE reporting.", table_cell)
        ],
        [
            Paragraph("Security & Recovery Flow", table_cell_bold),
            Paragraph("Single-Sign-On / Persistent Workstation Session", table_cell),
            Paragraph("<b>4-Step Onboarding + Technician Service Reset</b>", table_cell_bold),
            Paragraph("Mobile handles multi-user sign-ins and self-service technician recovery.", table_cell)
        ]
    ]
    t_comp = Table(comp_data, colWidths=[105, 125, 125, 132])
    t_comp.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_comp)

    # =========================================================================
    # SECTION 8: NETWORK RESILIENCE & TROUBLESHOOTING
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 8: NETWORK RESILIENCE & TROUBLESHOOTING", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    res_data = [
        [Paragraph("Fault Symptom", table_cell_header), Paragraph("Root Cause Analysis", table_cell_header), Paragraph("Standard Corrective Action Procedure", table_cell_header)],
        [
            Paragraph("Mobile Shows 'Waiting for Readings'", table_cell_bold),
            Paragraph("1. No internet on 4G dongle.<br/>2. Firebase host blocked.<br/>3. Slave head paused.", table_cell),
            Paragraph("1. Verify 4G dongle cellular LED.<br/>2. Open phone browser and test internet.<br/>3. In Slave serial console, type 'STATUS' to check cloud_head vs next_id.", table_cell)
        ],
        [
            Paragraph("Mobile Push Notifications Not Firing", table_cell_bold),
            Paragraph("1. Battery optimization killing service.<br/>2. Notification channel muted.", table_cell),
            Paragraph("1. Set Android Battery Optimization to 'Unrestricted' for Cherry SPC.<br/>2. Open Android App Info → Notifications → Enable 'Live Scrap Alarms'.", table_cell)
        ],
        [
            Paragraph("PC Cloud Displays 'Offline Cache'", table_cell_bold),
            Paragraph("Network socket disconnected from Firebase Realtime Database.", table_cell),
            Paragraph("1. Check browser internet connection.<br/>2. Perform hard refresh (Ctrl + F5).<br/>3. Verify Firebase host reachability.", table_cell)
        ],
        [
            Paragraph("Invalid Technician Service ID Error", table_cell_bold),
            Paragraph("1. Misspelled ID/password.<br/>2. Non-existent technician code.", table_cell),
            Paragraph("1. Ensure ID is in format 'CHERRY-SVC-001' to '010'.<br/>2. Passwords are case-sensitive (e.g. Svc@Cherry#579).<br/>3. Contact support desk.", table_cell)
        ]
    ]
    t_res = Table(res_data, colWidths=[120, 140, 227])
    t_res.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_res)
    story.append(Spacer(1, 25))

    # Formal Sign-off Block
    sign_data = [
        [Paragraph("<b>Prepared By:</b>", table_cell_bold), Paragraph("<b>Reviewed By:</b>", table_cell_bold), Paragraph("<b>Approved By:</b>", table_cell_bold)],
        [Spacer(1, 28), Spacer(1, 28), Spacer(1, 28)],
        [Paragraph("Cloud Systems Engineer<br/>Cherry Precision Products", table_cell), Paragraph("Quality Metrology Lead<br/>Cherry Precision Products", table_cell), Paragraph("Director of Plant Operations<br/>Cherry Precision Products", table_cell)],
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

    doc.build(story, canvasmaker=CloudNumberedCanvas)
    print(f"Cloud SOP PDF successfully generated at: {output_path}")

if __name__ == '__main__':
    out_file = r"d:\cherry_spc_project\CHERRY_SPC\CHERRY_SPC_CLOUD_SOP.pdf"
    build_cloud_sop_pdf(out_file)
