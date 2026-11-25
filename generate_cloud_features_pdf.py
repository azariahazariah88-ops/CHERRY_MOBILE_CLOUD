"""
Generate Comprehensive PDF Document:
CHERRY SPC CLOUD ECOSYSTEM: MOBILE CLOUD FEATURES, PC CLOUD FEATURES,
AND COMPLETE COMPARATIVE SPECIFICATION & DIFFERENCE ANALYSIS.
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

class FeaturesNumberedCanvas(canvas.Canvas):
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
            self.setStrokeColor(colors.HexColor("#0284C7")) # Sky Blue
            self.setLineWidth(3)
            self.rect(36, 36, 595.27 - 72, 841.89 - 72)
            self.setStrokeColor(colors.HexColor("#0F172A")) # Navy
            self.setLineWidth(0.8)
            self.rect(40, 40, 595.27 - 80, 841.89 - 80)
            self.restoreState()
            return

        self.saveState()
        # Header
        self.setFont("Helvetica-Bold", 7.5)
        self.setFillColor(colors.HexColor("#0F172A"))
        self.drawString(54, 802, "CHERRY PRECISION PRODUCTS")
        self.setFont("Helvetica", 7.5)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(185, 802, "|  SPECIFICATION: PC CLOUD & MOBILE CLOUD FEATURES & DIFFERENCES")
        self.drawRightString(541, 802, "DOC-QC-FEAT-2026  ·  REV 1.0")

        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.6)
        self.line(54, 794, 541, 794)

        # Footer
        self.line(54, 44, 541, 44)
        self.setFont("Helvetica-Bold", 7)
        self.setFillColor(colors.HexColor("#0284C7"))
        self.drawString(54, 32, "ENTERPRISE CLOUD METROLOGY")
        self.setFont("Helvetica", 7)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(175, 32, "·  Smart Quality Engineering & Industry 4.0 Infrastructure  ·  Internal Technical Specification")
        self.drawRightString(541, 32, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def create_callout(title, text, kind="info", width=487):
    palette = {
        "info": {"bg": "#F0F9FF", "border": "#0284C7", "title_color": "#0369A1", "tag": "TECHNICAL NOTE"},
        "mobile": {"bg": "#F5F3FF", "border": "#7C3AED", "title_color": "#6D28D9", "tag": "MOBILE CLOUD EXCLUSIVE"},
        "pc": {"bg": "#EFF6FF", "border": "#2563EB", "title_color": "#1D4ED8", "tag": "PC CLOUD EXCLUSIVE"},
        "warn": {"bg": "#FFFBEB", "border": "#D97706", "title_color": "#B45309", "tag": "OPERATIONAL COMPLIANCE"},
        "success": {"bg": "#ECFDF5", "border": "#059669", "title_color": "#047857", "tag": "ARCHITECTURAL BENEFIT"},
        "critical": {"bg": "#FEF2F2", "border": "#DC2626", "title_color": "#991B1B", "tag": "SECURITY & ACCESS CONTROL"}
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
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 9),
        ('RIGHTPADDING', (0,0), (-1,-1), 9),
    ]))
    return t


def build_pdf(output_path):
    doc = SimpleDocTemplate(output_path, pagesize=A4, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)

    # Styles
    title_style = ParagraphStyle('CoverTitle', fontName='Helvetica-Bold', fontSize=21, leading=25, textColor=colors.HexColor("#0F172A"), alignment=1)
    subtitle_style = ParagraphStyle('CoverSubtitle', fontName='Helvetica', fontSize=11, leading=14.5, textColor=colors.HexColor("#0284C7"), alignment=1)
    h1_style = ParagraphStyle('H1', fontName='Helvetica-Bold', fontSize=12, leading=15.5, textColor=colors.HexColor("#0F172A"), spaceBefore=12, spaceAfter=5, keepWithNext=True)
    h2_style = ParagraphStyle('H2', fontName='Helvetica-Bold', fontSize=9.5, leading=13, textColor=colors.HexColor("#1E293B"), spaceBefore=8, spaceAfter=3, keepWithNext=True)
    body_style = ParagraphStyle('BodyDark', fontName='Helvetica', fontSize=8.2, leading=11.5, textColor=colors.HexColor("#334155"), spaceAfter=4)
    body_bold = ParagraphStyle('BodyBold', fontName='Helvetica-Bold', fontSize=8.2, leading=11.5, textColor=colors.HexColor("#0F172A"))
    code_style = ParagraphStyle('Code', fontName='Courier', fontSize=7.2, leading=9.5, textColor=colors.HexColor("#0F172A"))
    table_cell = ParagraphStyle('TC', fontName='Helvetica', fontSize=7.2, leading=10, textColor=colors.HexColor("#1E293B"))
    table_cell_bold = ParagraphStyle('TCB', fontName='Helvetica-Bold', fontSize=7.2, leading=10, textColor=colors.HexColor("#0F172A"))
    table_cell_header = ParagraphStyle('TCH', fontName='Helvetica-Bold', fontSize=7.8, leading=10.5, textColor=colors.white)

    story = []

    # =========================================================================
    # COVER PAGE
    # =========================================================================
    story.append(Spacer(1, 35))

    logo_path = r"d:\cherry_spc_project\CHERRY_SPC\settings\cherry_full_logo.png"
    if os.path.exists(logo_path):
        try:
            story.append(Image(logo_path, width=210, height=60))
            story.append(Spacer(1, 16))
        except Exception:
            pass

    story.append(Paragraph("TECHNICAL SPECIFICATION & COMPARISON GUIDE", title_style))
    story.append(Spacer(1, 5))
    story.append(Paragraph("CHERRY SPC CLOUD: MOBILE CLOUD vs. PC CLOUD ECOSYSTEM", subtitle_style))
    story.append(Spacer(1, 12))

    badge_data = [[
        Paragraph("<b>DOCUMENT ID:</b> DOC-QC-FEAT-2026", body_style),
        Paragraph("<b>RELEASE DATE:</b> 21-NOV-2026", body_style),
        Paragraph("<b>REVISION LEVEL:</b> v1.0 (Official)", body_style)
    ]]
    badge_tab = Table(badge_data, colWidths=[162, 162, 163])
    badge_tab.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F1F5F9")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#CBD5E1")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(badge_tab)
    story.append(Spacer(1, 16))

    meta_rows = [
        [Paragraph("System Under Specification", table_cell_bold), Paragraph("<b>Cherry SPC Cloud Ecosystem</b> (Web Desktop Workstation & Native Android Mobile Suite)", table_cell)],
        [Paragraph("Document Purpose", table_cell_bold), Paragraph("Exhaustive catalog of features for Mobile Cloud and PC Cloud, detailed platform differences, and architectural division of labor.", table_cell)],
        [Paragraph("Target Audience", table_cell_bold), Paragraph("Plant Directors, Quality Control Managers, Metrology Engineers, Shift In-Charges, Shopfloor Supervisors, and System Administrators.", table_cell)],
        [Paragraph("Cloud Pipeline Infrastructure", table_cell_bold), Paragraph("Google Firebase Realtime Database (REST HTTPS Ingestion / Bidirectional WebSocket Event Streams)", table_cell)],
        [Paragraph("Compliance Scope", table_cell_bold), Paragraph("ISO 9001:2015 Clause 9.1 (Monitoring & Measurement) & IATF 16949 Section 7.1.5 Metrological Traceability", table_cell)],
        [Paragraph("Engineering Sign-Off", table_cell_bold), Paragraph("Quality Assurance Directorate & Embedded IoT Solutions Division · Cherry Precision Products Pvt Ltd", table_cell)],
    ]
    t_meta = Table(meta_rows, colWidths=[140, 347])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,-1), colors.HexColor("#F8FAFC")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('TOPPADDING', (0,0), (-1,-1), 4.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4.5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 16))

    story.append(create_callout(
        "EXECUTIVE SUMMARY & OPERATIONAL MANDATE",
        "The <b>Cherry SPC Cloud</b> ecosystem is deliberately partitioned into two complementary platforms: "
        "the <b>PC Cloud Workstation</b> (for centralized quality management, engineering tolerance setup, deep SPC mathematics, "
        "and multi-station command center oversight) and the <b>Mobile Cloud Application</b> (for handheld machine-side mobility, "
        "analog visual needle feedback, and 24/7 background audio/haptic scrap alarms). This document details every feature of both "
        "platforms and articulates exactly how and why they differ.",
        "info"
    ))
    story.append(Spacer(1, 18))

    toc_title = ParagraphStyle('TOCTitle', fontName='Helvetica-Bold', fontSize=9, textColor=colors.HexColor("#0F172A"))
    toc_data = [
        [Paragraph("<b>SECTION 1:</b> Ecosystem Vision & Strategic Division of Labor", toc_title), Paragraph("Page 2", body_style)],
        [Paragraph("<b>SECTION 2:</b> Mobile Cloud Application: Comprehensive Features Catalog", toc_title), Paragraph("Page 2", body_style)],
        [Paragraph("<b>SECTION 3:</b> PC Cloud Workstation: Comprehensive Features Catalog", toc_title), Paragraph("Page 4", body_style)],
        [Paragraph("<b>SECTION 4:</b> Comprehensive Differences Between PC Cloud & Mobile Cloud", toc_title), Paragraph("Page 6", body_style)],
        [Paragraph("<b>SECTION 5:</b> Exclusive Features Breakdown (What One Has That The Other Doesn't)", toc_title), Paragraph("Page 7", body_style)],
        [Paragraph("<b>SECTION 6:</b> Industrial Network Resilience & Engineering Sign-Off Block", toc_title), Paragraph("Page 8", body_style)],
    ]
    t_toc = Table(toc_data, colWidths=[400, 87])
    t_toc.setStyle(TableStyle([
        ('LINEBELOW', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(t_toc)

    # =========================================================================
    # SECTION 1: ARCHITECTURAL VISION & STRATEGY
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 1: ECOSYSTEM VISION & STRATEGIC DIVISION OF LABOR", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "Modern precision manufacturing requires both centralized quality governance and responsive, machine-side agility. "
        "Rather than creating a single compromised interface, Cherry Precision Products architected two dedicated applications "
        "powered by a unified, sub-second cloud ingestion backbone:",
        body_style
    ))

    strat_rows = [
        [Paragraph("Dimension", table_cell_header), Paragraph("PC Cloud Workstation (Web Desktop)", table_cell_header), Paragraph("Mobile Cloud Application (Android APK)", table_cell_header)],
        [
            Paragraph("Strategic Purpose", table_cell_bold),
            Paragraph("Central factory quality command, master data governance, shift scheduling, and deep statistical process analysis.", table_cell),
            Paragraph("Handheld mobility, machine-side verification, visual part-centering, and instant sensory notification of quality scrap.", table_cell)
        ],
        [
            Paragraph("Primary Environment", table_cell_bold),
            Paragraph("Quality Assurance labs, Plant Director offices, multi-monitor operations control rooms, and engineering desks.", table_cell),
            Paragraph("Active shopfloor machining bays, CNC spindle stations, roaming supervisor routes, and plant handover meetings.", table_cell)
        ],
        [
            Paragraph("Target Form Factor", table_cell_bold),
            Paragraph("Desktop monitors and multi-screen workstations (1080p, 2K, 4K UHD) with full keyboard and mouse precision.", table_cell),
            Paragraph("Android smartphones and industrial rugged shopfloor tablets with touch-optimized, glove-friendly ergonomics.", table_cell)
        ],
        [
            Paragraph("Operating Architecture", table_cell_bold),
            Paragraph("Enterprise Single Page Web Application connected via WebSocket real-time event listeners.", table_cell),
            Paragraph("Native Android application with low-power 24/7 background foreground service (PlantMonitorService.java).", table_cell)
        ]
    ]
    t_strat = Table(strat_rows, colWidths=[95, 196, 196])
    t_strat.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_strat)
    story.append(Spacer(1, 8))

    story.append(create_callout(
        "UNIFIED SINGLE SOURCE OF TRUTH",
        "Both PC Cloud and Mobile Cloud synchronize against the exact same Google Firebase Realtime Database. "
        "Any tolerance update, component change, or shift modification approved on the PC Cloud immediately reflects on all "
        "mobile devices in under 300 ms. In turn, every measurement captured on the shopfloor streams simultaneously to both interfaces.",
        "success"
    ))

    # =========================================================================
    # SECTION 2: MOBILE CLOUD APPLICATION FEATURES
    # =========================================================================
    story.append(Spacer(1, 10))
    story.append(Paragraph("SECTION 2: MOBILE CLOUD APPLICATION — COMPREHENSIVE FEATURES", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#7C3AED"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The <b>Mobile Cloud Application</b> (Android APK) delivers specialized capabilities designed for mobile users:",
        body_style
    ))

    mob_list = [
        [
            Paragraph("<b>1. Analog-Style SVG Live Gauge Needle Dial</b>", table_cell_bold),
            Paragraph("A high-precision, interactive circular dial with colored tolerance arcs (Green = In Spec, Yellow = Warning, Red = Out of Spec). "
                      "As measurements stream from the gauge, the analog needle animates instantaneously, providing immediate visual feedback on part centering "
                      "relative to nominal drawing specifications.", table_cell)
        ],
        [
            Paragraph("<b>2. 24/7 Native Background Service (PlantMonitorService.java)</b>", table_cell_bold),
            Paragraph("Runs continuously as an Android Foreground Service with a persistent notification tray icon. Maintains an active low-overhead "
                      "cloud socket even when the app is minimized or the phone screen is completely locked and in sleep mode.", table_cell)
        ],
        [
            Paragraph("<b>3. Audible & Haptic Scrap Alarms</b>", table_cell_bold),
            Paragraph("When a part is graded <b>REJECTED</b> or <b>REWORK</b>, the mobile device immediately triggers a multi-sensory alarm: "
                      "a distinct high-frequency audio chime paired with a vigorous haptic vibration pattern specifically engineered to penetrate loud shopfloor environments.", table_cell)
        ],
        [
            Paragraph("<b>4. Auto-Boot Persistence Engine (BootReceiver.java)</b>", table_cell_bold),
            Paragraph("Listens for Android's <code>RECEIVE_BOOT_COMPLETED</code> system broadcast. Automatically initiates the background monitoring "
                      "service whenever the device powers on or reboots, ensuring zero supervisor downtime without requiring manual app launch.", table_cell)
        ],
        [
            Paragraph("<b>5. Machine-Side Spindle Audits & Station Drill-Down</b>", table_cell_bold),
            Paragraph("Quality technicians can audit individual CNC machines (AG-01 to AG-08) directly at the machining spindle. Clicking any station "
                      "opens a deep-dive view displaying sub-second dimensional trend curves, recent batch readings, and machine operational state.", table_cell)
        ]
    ]
    t_mob1 = Table(mob_list, colWidths=[140, 347])
    t_mob1.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('ROWBACKGROUNDS', (0,0), (-1,-1), [colors.HexColor("#FBFBFE"), colors.white]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_mob1)

    # Continued Mobile Features on Page 3
    story.append(PageBreak())
    story.append(Paragraph("SECTION 2: MOBILE CLOUD APPLICATION FEATURES (CONTINUED)", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#7C3AED"), spaceBefore=2, spaceAfter=8))

    mob_list_cont = [
        [
            Paragraph("<b>6. Shift Production Reports & One-Tap CSV Export</b>", table_cell_bold),
            Paragraph("Aggregates production data filtered by active shift (General, Shift 1, 2, or 3). Displays total inspected count, accepted count, "
                      "reject count, rework count, and yield percentage. Allows supervisors to export clean CSV audit sheets directly to phone storage for handover reporting.", table_cell)
        ],
        [
            Paragraph("<b>7. Touch-Optimized Industrial UX & Dark/Light Themes</b>", table_cell_bold),
            Paragraph("Designed specifically for industrial touchscreens and gloved use. Features large touch targets, high-contrast typography readable under factory lighting, "
                      "and instantaneous toggling between sleek Dark Mode and high-visibility Light Mode.", table_cell)
        ],
        [
            Paragraph("<b>8. Four-Step Enterprise Onboarding Wizard</b>", table_cell_bold),
            Paragraph("A structured setup sequence guiding new installations: Step 1 verifies master factory authorization; Step 2 records company name, unit, and bay location; "
                      "Step 3 establishes administrator credentials; Step 4 assigns role-based permissions.", table_cell)
        ],
        [
            Paragraph("<b>9. Role-Based Access Control (RBAC)</b>", table_cell_bold),
            Paragraph("Distinguishes between <b>Administrator</b> (full authority to review configurations and authorized UUIDs) and <b>Operator/User</b> "
                      "(restricted view-only access to live dials, machine cards, and production logs; critical engineering settings are securely locked).", table_cell)
        ],
        [
            Paragraph("<b>10. Technician Service Password Reset (10 Authorized IDs)</b>", table_cell_bold),
            Paragraph("A formal, professional recovery modal positioned below the password field. Verifies credentials against 10 pre-authorized Cherry Precision Service IDs "
                      "(<code>CHERRY-SVC-001</code> to <code>010</code>). Upon technician sign-off, allows authenticated password reset with SHA-256 cloud synchronization.", table_cell)
        ],
        [
            Paragraph("<b>11. Real-Time Dynamic Station Status Badges</b>", table_cell_bold),
            Paragraph("Displays live station status pills: <b>Active</b> (operating normally), <b>Inactive</b> (exceeded idle threshold), <b>On Break</b> (during lunch/tea windows), "
                      "<b>Off-Shift</b> (outside shift hours), or <b>Non-Operational</b> (machine under maintenance or changeover).", table_cell)
        ],
        [
            Paragraph("<b>12. Live Network Disconnection & Resync Indicator</b>", table_cell_bold),
            Paragraph("A visual banner alerts the user if mobile Wi-Fi or cellular data drops. Once reconnected, the app automatically pulls cached readings from Firebase without requiring a manual refresh.", table_cell)
        ]
    ]
    t_mob2 = Table(mob_list_cont, colWidths=[140, 347])
    t_mob2.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('ROWBACKGROUNDS', (0,0), (-1,-1), [colors.HexColor("#FBFBFE"), colors.white]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_mob2)
    story.append(Spacer(1, 10))

    story.append(create_callout(
        "ANDROID BATTERY OPTIMIZATION MANDATE",
        "To guarantee that audible chimes and haptic vibrations fire with zero delay when the screen is locked, "
        "users must set Battery Optimization for <b>Cherry SPC</b> to <b>'Unrestricted'</b> in Android OS settings. "
        "This prevents the operating system's Doze daemon from sleeping the background WebSocket socket.",
        "warn"
    ))

    # =========================================================================
    # SECTION 3: PC CLOUD WORKSTATION FEATURES
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 3: PC CLOUD WORKSTATION — COMPREHENSIVE FEATURES", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2563EB"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The <b>PC Cloud Workstation</b> (Desktop Web App) serves as the centralized Quality Command Center for factory operations:",
        body_style
    ))

    pc_list = [
        [
            Paragraph("<b>1. Multi-Monitor Command Center Layout</b>", table_cell_bold),
            Paragraph("Optimized for widescreen desktop displays (1080p, 1440p, 4K UHD). Delivers high-density multi-station visualization across "
                      "QC command rooms, metrology labs, and plant management control centers.", table_cell)
        ],
        [
            Paragraph("<b>2. Factory-Wide Production Yield Banner</b>", table_cell_bold),
            Paragraph("Real-time aggregate production counters displaying Total Parts Inspected, Total Accepted (Green), Total Rejected (Red), "
                      "Total Rework (Yellow), and Overall Factory Quality Yield % across all active CNC machines.", table_cell)
        ],
        [
            Paragraph("<b>3. Multi-Station Fleet Grid (AG-01 to AG-08)</b>", table_cell_bold),
            Paragraph("Individual telemetry cards for every connected station showing live dimensional readout, part nominal target, upper/lower spec limits, "
                      "linear tolerance deviation bar, process drift arrows, and current station operational state.", table_cell)
        ],
        [
            Paragraph("<b>4. Global Chronological Inspection Feed</b>", table_cell_bold),
            Paragraph("A live stream displaying every part inspected across all stations in chronological sequence. Features instant visual grading badges, "
                      "component name, CNC machine code, tolerance deviation, and highlighted scrap borders.", table_cell)
        ],
        [
            Paragraph("<b>5. Full CRUD Plant Masters Management</b>", table_cell_bold),
            Paragraph("Comprehensive administrative management directly from the settings panel:<br/>"
                      "• <b>Component Master:</b> Drawing Nominal Target, Upper Spec Limit (USL), Lower Spec Limit (LSL), Warning Zone Offsets.<br/>"
                      "• <b>Machine Master:</b> CNC Machine ID (CNC-01, CNC-02...), Bay Allocation, Line Mapping.<br/>"
                      "• <b>Operator Master:</b> Operator Badge ID, Full Name, Department, Shift Allocation.<br/>"
                      "<i>Changes commit instantly and push to all connected mobile devices factory-wide.</i>", table_cell)
        ],
        [
            Paragraph("<b>6. Interactive SPC Chart Expand Modal</b>", table_cell_bold),
            Paragraph("Full-screen interactive pan and zoom modal capable of inspecting 5,000+ subgroup samples without browser lag. "
                      "Users can click any sample point to inspect timestamp, operator badge, machine code, and raw deviation.", table_cell)
        ],
        [
            Paragraph("<b>7. Gaussian Normal Distribution & Bell Curve Overlay</b>", table_cell_bold),
            Paragraph("Dynamically calculates frequency distribution histograms of measurement data and superimposes a theoretical Gaussian normal bell curve. "
                      "Instantly reveals process skewness, kurtosis, and centering relative to engineering drawing nominals.", table_cell)
        ]
    ]
    t_pc1 = Table(pc_list, colWidths=[140, 347])
    t_pc1.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('ROWBACKGROUNDS', (0,0), (-1,-1), [colors.HexColor("#F8FAFC"), colors.white]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_pc1)

    # Continued PC Features on Page 5
    story.append(PageBreak())
    story.append(Paragraph("SECTION 3: PC CLOUD WORKSTATION FEATURES (CONTINUED)", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2563EB"), spaceBefore=2, spaceAfter=8))

    pc_list_cont = [
        [
            Paragraph("<b>8. Real-Time Capability Indices (Cp, Cpk, Pp, Ppk)</b>", table_cell_bold),
            Paragraph("Calculates statistical process capability (Cp, Cpk) and process performance (Pp, Ppk) in real time. Automatically computes "
                      "grand mean (&mu;), standard deviation (&sigma;), Upper Control Limit (UCL = &mu; + 3&sigma;), and Lower Control Limit (LCL = &mu; - 3&sigma;).", table_cell)
        ],
        [
            Paragraph("<b>9. Western Electric Statistical Trend Detection Rules</b>", table_cell_bold),
            Paragraph("Automated algorithmic surveillance detecting statistical process anomalies:<br/>"
                      "• <b>Rule 1:</b> One point outside 3-sigma control limits.<br/>"
                      "• <b>Rule 2:</b> Two out of three consecutive points in Zone A (> 2-sigma).<br/>"
                      "• <b>Rule 3:</b> Four out of five consecutive points in Zone B (> 1-sigma).<br/>"
                      "• <b>Rule 4:</b> Eight consecutive points on one side of the centerline.<br/>"
                      "<i>Provides early warning of progressive tool wear, thermal expansion, or chuck clamping drift before scrap is produced.</i>", table_cell)
        ],
        [
            Paragraph("<b>10. Shift Scheduling: Safe Draft Preview & Commit</b>", table_cell_bold),
            Paragraph("Supports 1 Shift (General), 2 Shifts (12h), or 3 Shifts (8h) operational models. Selecting a preset updates the preview screen only (Draft Mode). "
                      "Settings commit to system memory and cloud synchronization <b>only when the user clicks 'Save Shift Timings to Cloud'</b>, preventing accidental disruption.", table_cell)
        ],
        [
            Paragraph("<b>11. Scheduled Break Inactivity Exclusion</b>", table_cell_bold),
            Paragraph("Quality managers configure scheduled break intervals (Morning Tea 10:15–10:30, Lunch 13:00–13:45, Evening Tea). During scheduled breaks, "
                      "stations display <b>'On Break (Break Name)'</b>. Inactivity during breaks is <b>strictly excluded from station idle timers</b>, preserving true machine OEE.", table_cell)
        ],
        [
            Paragraph("<b>12. Complete Inactive Station Downtime Data Log</b>", table_cell_bold),
            Paragraph("A dedicated audit log table recording all station downtime events: station name, idle duration, start/end timestamps, operational status, "
                      "and standardized downtime reason codes.", table_cell)
        ],
        [
            Paragraph("<b>13. Standardized Non-Operational Reason Governance</b>", table_cell_bold),
            Paragraph("Operators or supervisors can toggle stations to Non-Operational during tooling changeovers or machine breakdown. Reasons are strictly standardized to: "
                      "<b>1. No Production</b>, <b>2. Service</b>, <b>3. Others</b> (with mandatory operator explanation field).", table_cell)
        ],
        [
            Paragraph("<b>14. Admin Mobile Access Whitelist Configuration</b>", table_cell_bold),
            Paragraph("Allows Quality Administrators to configure authorized mobile UUIDs and technician access rights, preventing rogue devices from connecting to the factory cloud.", table_cell)
        ]
    ]
    t_pc2 = Table(pc_list_cont, colWidths=[140, 347])
    t_pc2.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('ROWBACKGROUNDS', (0,0), (-1,-1), [colors.HexColor("#F8FAFC"), colors.white]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_pc2)
    story.append(Spacer(1, 10))

    story.append(create_callout(
        "GOVERNANCE INTEGRITY MANDATE",
        "Critical engineering masters (Component drawings, tolerance thresholds, and shift schedules) can only be created, "
        "edited, or deleted from the <b>PC Cloud Workstation</b> by authorized Quality Administrators. Mobile devices are deliberately "
        "restricted to view-only access to prevent unauthorized tolerance tampering on shopfloor mobile phones.",
        "critical"
    ))

    # =========================================================================
    # SECTION 4: DETAILED DIFFERENCES (COMPARISON MATRIX)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 4: COMPREHENSIVE DIFFERENCES BETWEEN PC CLOUD & MOBILE CLOUD", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "The following matrix details the technical, operational, and architectural differences between the two platforms:",
        body_style
    ))

    diff_table_data = [
        [Paragraph("Functional Dimension", table_cell_header), Paragraph("PC Cloud Workstation", table_cell_header), Paragraph("Mobile Cloud Application", table_cell_header), Paragraph("Operational Impact & Justification", table_cell_header)],
        [
            Paragraph("Primary User Role", table_cell_bold),
            Paragraph("Plant Quality Heads, Metrology Engineers, Operations Managers.", table_cell),
            Paragraph("Shift In-Charges, Line Supervisors, Roaming Machine Operators.", table_cell),
            Paragraph("PC enables holistic plant control; Mobile enables rapid machine-side action.", table_cell)
        ],
        [
            Paragraph("Form Factor & UI", table_cell_bold),
            Paragraph("Multi-Monitor Desktop Display (1080p / 4K UHD), Keyboard/Mouse navigation.", table_cell),
            Paragraph("Handheld Touch Interface (Android Phones & Tablets), Glove-friendly touch targets.", table_cell),
            Paragraph("Desktop maximizes visual information density; Mobile maximizes physical portability.", table_cell)
        ],
        [
            Paragraph("Alert Mechanism", table_cell_bold),
            Paragraph("In-App Notification Drawer + Browser Audio Chime.", table_cell),
            Paragraph("<b>Native 24/7 Foreground Service + Haptic Vibration + Audio Alarm</b>.", table_cell_bold),
            Paragraph("Mobile penetrates noisy CNC bays and alerts supervisors even when phone is locked.", table_cell)
        ],
        [
            Paragraph("Gauge Display", table_cell_bold),
            Paragraph("Multi-Station Sparklines, Linear Tolerance Bars, and Drift Arrows.", table_cell),
            Paragraph("<b>Analog-Style SVG Live Needle Gauge Dial</b> with Colored Arcs.", table_cell_bold),
            Paragraph("Analog dial provides instantaneous intuitive feedback on part centering to operators.", table_cell)
        ],
        [
            Paragraph("SPC Capabilities", table_cell_bold),
            Paragraph("<b>Interactive SPC Expand Modal, Gaussian Bell Curve, Western Electric Rules</b>.", table_cell_bold),
            Paragraph("Summary Cpk KPI Cards and Touch-Scroll Trend Charts.", table_cell),
            Paragraph("PC workstation handles deep mathematical root-cause analysis; mobile summarizes health.", table_cell)
        ],
        [
            Paragraph("Plant Masters Control", table_cell_bold),
            Paragraph("<b>Full CRUD Management</b> (Parts, Drawings, Machines, Operators).", table_cell_bold),
            Paragraph("View-Only Inspection & Whitelist Access.", table_cell),
            Paragraph("Prevents accidental or unauthorized drawing parameter alterations from mobile phones.", table_cell)
        ],
        [
            Paragraph("Shift Scheduling", table_cell_bold),
            Paragraph("<b>Draft Preset Preview & Commit</b> + Scheduled Break Exclusions.", table_cell_bold),
            Paragraph("Automated Real-Time Cloud Configuration Sync.", table_cell),
            Paragraph("Centralizes factory-wide shift governance from the Quality Assurance office.", table_cell)
        ],
        [
            Paragraph("Downtime Auditing", table_cell_bold),
            Paragraph("<b>Complete Inactive Station Data Log Table</b> with Custom Remarks.", table_cell_bold),
            Paragraph("Live Station Status Badges (Active, Break, Off-Shift).", table_cell),
            Paragraph("PC maintains detailed downtime records for Lean Six Sigma OEE reporting.", table_cell)
        ],
        [
            Paragraph("Security & Recovery", table_cell_bold),
            Paragraph("Persistent Workstation Session / Single-Sign-On.", table_cell),
            Paragraph("<b>4-Step Onboarding Wizard + Technician Service Reset (10 IDs)</b>.", table_cell_bold),
            Paragraph("Mobile handles multi-user devices with two-stage technician recovery protocol.", table_cell)
        ]
    ]
    t_diff = Table(diff_table_data, colWidths=[90, 130, 135, 132])
    t_diff.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 3.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3.5),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_diff)

    # =========================================================================
    # SECTION 5: EXCLUSIVE FEATURES BREAKDOWN
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 5: EXCLUSIVE FEATURES BREAKDOWN", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "To provide absolute clarity, the following breakdown highlights features that are <b>exclusive</b> to each platform:",
        body_style
    ))

    story.append(create_callout(
        "EXCLUSIVE TO MOBILE CLOUD (NOT IN PC CLOUD)",
        "The following features exist exclusively in the Mobile Cloud Android APK:<br/>"
        "• <b>24/7 Android Foreground Service (PlantMonitorService.java):</b> Keeps cloud socket alive with phone asleep.<br/>"
        "• <b>Auto-Boot Daemon (BootReceiver.java):</b> Auto-restarts monitoring service on phone reboot.<br/>"
        "• <b>Haptic Vibration & Audible Chimes:</b> Sensory alarms specifically tuned for noisy shopfloor environments.<br/>"
        "• <b>Analog-Style SVG Live Gauge Needle Dial:</b> Circular needle gauge dial with colored tolerance arcs.<br/>"
        "• <b>4-Step Self-Service Onboarding Wizard:</b> Mobile device enterprise registration workflow.<br/>"
        "• <b>Technician Password Recovery Modal:</b> Two-stage recovery verified against 10 Cherry Service IDs.<br/>"
        "• <b>One-Tap Mobile CSV Export:</b> Instant export to phone storage for WhatsApp/Email shift handover.",
        "mobile"
    ))
    story.append(Spacer(1, 12))

    story.append(create_callout(
        "EXCLUSIVE TO PC CLOUD WORKSTATION (NOT IN MOBILE CLOUD)",
        "The following features exist exclusively in the PC Cloud Desktop Workstation:<br/>"
        "• <b>Full CRUD Plant Masters:</b> Create, edit, and delete Component Dimensions, CNC Machines, and Operators.<br/>"
        "• <b>Interactive SPC Expand Modal:</b> Full-screen pan/zoom analysis across thousands of subgroup samples.<br/>"
        "• <b>Gaussian Normal Distribution & Bell Curve Overlay:</b> Dynamic frequency binning and normal distribution curves.<br/>"
        "• <b>Western Electric Trend Rules:</b> Algorithmic detection of Zone A/B shifts, tool wear, and thermal drift.<br/>"
        "• <b>Shift Scheduling Draft & Commit:</b> 2-step preview and cloud commit protecting active production.<br/>"
        "• <b>Scheduled Break Idle Exclusions:</b> Automatically excludes Lunch/Tea from idle counters to preserve true OEE.<br/>"
        "• <b>Complete Inactive Data Log Table:</b> Full historical log of all machine downtime events and custom operator remarks.<br/>"
        "• <b>Multi-Monitor Fleet Command Center:</b> Simultaneous high-density oversight across all factory stations (AG-01 to AG-08).",
        "pc"
    ))
    story.append(Spacer(1, 14))

    # User Workflow Matrix
    story.append(Paragraph("<b>5.1 User Persona & Workflow Integration:</b>", h2_style))
    role_data = [
        [Paragraph("Plant Role", table_cell_header), Paragraph("Primary Platform", table_cell_header), Paragraph("Daily Workflow & Exclusive Capabilities Utilized", table_cell_header)],
        [
            Paragraph("Quality Manager / Head", table_cell_bold),
            Paragraph("PC Cloud Workstation", table_cell),
            Paragraph("Configures component tolerances; defines shift schedules; reviews Western Electric SPC trends; audits plant-wide yield %; investigates downtime reasons.", table_cell)
        ],
        [
            Paragraph("Metrology Engineer", table_cell_bold),
            Paragraph("PC Cloud Workstation", table_cell),
            Paragraph("Performs statistical capability studies (Cp, Cpk, Pp, Ppk); inspects Gaussian distribution bell curve overlays; updates CNC tooling allocations.", table_cell)
        ],
        [
            Paragraph("Shift Supervisor / In-Charge", table_cell_bold),
            Paragraph("Mobile Cloud App", table_cell),
            Paragraph("Carries mobile phone across shopfloor; receives instant haptic scrap alarms; conducts machine-side audits; exports shift handover CSV reports.", table_cell)
        ],
        [
            Paragraph("CNC Machine Operator", table_cell_bold),
            Paragraph("Mobile Cloud App", table_cell),
            Paragraph("Monitors analog SVG live needle gauge dial during part inspection to verify dimensional centering relative to drawing nominals.", table_cell)
        ]
    ]
    t_role = Table(role_data, colWidths=[110, 110, 267])
    t_role.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 3.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3.5),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_role)

    # =========================================================================
    # SECTION 6: RESILIENCE & SIGN-OFF
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("SECTION 6: INDUSTRIAL NETWORK RESILIENCE & ENGINEERING SIGN-OFF", h1_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0284C7"), spaceBefore=2, spaceAfter=8))

    story.append(Paragraph(
        "A critical strength of the Cherry SPC architecture is its ability to operate simultaneously over local intranet "
        "and global cloud using a single, cost-effective 4G Wi-Fi dongle:",
        body_style
    ))

    res_rows = [
        [Paragraph("Operational Path", table_cell_header), Paragraph("Physical Route", table_cell_header), Paragraph("Data Format", table_cell_header), Paragraph("Offline Independence & Resilience", table_cell_header)],
        [
            Paragraph("1. Offline Local Path (100% Fail-Safe)", table_cell_bold),
            Paragraph("Slave ESP32 &rarr; Local Wi-Fi &rarr; Master ESP32 &rarr; USB &rarr; PC", table_cell),
            Paragraph("59-byte raw ASCII frame", code_style),
            Paragraph("<b>100% Offline.</b> Operates even if 4G SIM runs out of data or tower signal is lost. Local production never halts.", table_cell)
        ],
        [
            Paragraph("2. Online Cloud Path (Simultaneous)", table_cell_bold),
            Paragraph("Slave ESP32 &rarr; 4G Uplink &rarr; Firebase Cloud &rarr; PC & Mobile", table_cell),
            Paragraph("RFC 8259 JSON (dual str/val)", code_style),
            Paragraph("<b>Real-time Cloud.</b> Background FreeRTOS task on Core 0 streams to PC Workstations and Mobile Fleet in < 300 ms.", table_cell)
        ],
        [
            Paragraph("3. Network Restoration & Flash Sync", table_cell_bold),
            Paragraph("LittleFS Flash Queue (/q_X.txt) &rarr; Burst Upload", table_cell),
            Paragraph("Sequential JSON stream", code_style),
            Paragraph("<b>Zero Data Loss.</b> Slave flash holds up to 20,000 readings during cellular blackout; syncs automatically upon reconnection.", table_cell)
        ]
    ]
    t_res = Table(res_rows, colWidths=[110, 120, 110, 147])
    t_res.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0F172A")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E1")),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F8FAFC")]),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t_res)
    story.append(Spacer(1, 14))

    story.append(create_callout(
        "ENTERPRISE METROLOGY STANDARDS CONFORMANCE",
        "The dual-platform Cherry SPC Cloud ecosystem conforms to <b>ISO 9001:2015 Clause 9.1</b> (Monitoring, measurement, "
        "analysis and evaluation) and <b>IATF 16949 Section 7.1.5</b> (Monitoring and measuring resources). The system provides "
        "verbatim metrological traceability from raw gauge ASCII capture to cloud-archived statistical process capability records.",
        "success"
    ))
    story.append(Spacer(1, 22))

    # Formal Sign-off Block
    sign_data = [
        [Paragraph("<b>Prepared By:</b>", table_cell_bold), Paragraph("<b>Reviewed By:</b>", table_cell_bold), Paragraph("<b>Approved By:</b>", table_cell_bold)],
        [Spacer(1, 30), Spacer(1, 30), Spacer(1, 30)],
        [
            Paragraph("Cloud Systems Architect<br/>Cherry Precision Products", table_cell),
            Paragraph("Quality Metrology Lead<br/>Cherry Precision Products", table_cell),
            Paragraph("Director of Plant Operations<br/>Cherry Precision Products", table_cell)
        ],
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

    doc.build(story, canvasmaker=FeaturesNumberedCanvas)
    print(f"Features and Differences PDF successfully generated at: {output_path}")

if __name__ == '__main__':
    out_file = r"d:\cherry_spc_project\CHERRY_SPC\CHERRY_SPC_CLOUD_FEATURES_AND_DIFFERENCES.pdf"
    build_pdf(out_file)
