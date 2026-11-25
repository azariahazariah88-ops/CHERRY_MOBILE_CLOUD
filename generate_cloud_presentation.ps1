<#
================================================================================
CHERRY SPC CLOUD PLATFORM - EXECUTIVE PRESENTATION GENERATOR (FIXED RATIO)
Generates CHERRY_SPC_CLOUD_PRESENTATION.pptx (16:9 Widescreen, 12 Slides)
Strictly adheres to 960 x 540 pt dimensions with zero edge overflow.
================================================================================
#>

Add-Type -AssemblyName System.Drawing

function RGB($r, $g, $b) {
    return [System.Drawing.ColorTranslator]::ToOle([System.Drawing.Color]::FromArgb($r, $g, $b))
}

# Color Palette Constants
$COLOR_NAVY_DARK   = RGB 15 23 42     # #0F172A - Executive Navy
$COLOR_SLATE_DARK  = RGB 30 41 59     # #1E293B - Dark Slate
$COLOR_SLATE_MUTED = RGB 100 116 139  # #64748B - Muted Gray
$COLOR_SLATE_LIGHT = RGB 241 245 249  # #F1F5F9 - Light Slate Background
$COLOR_SLATE_BORDER= RGB 203 213 225  # #CBD5E1 - Border Gray
$COLOR_WHITE       = RGB 255 255 255  # #FFFFFF - Pure White
$COLOR_SKY_BLUE    = RGB 2 132 199    # #0284C7 - Accent Sky Blue
$COLOR_SKY_LIGHT   = RGB 240 249 255  # #F0F9FF - Sky Light Card
$COLOR_EMERALD     = RGB 16 185 129   # #10B981 - Pass / Green
$COLOR_EMERALD_BG  = RGB 236 253 245  # #ECFDF5 - Pass Background
$COLOR_AMBER       = RGB 217 119 6    # #D97706 - Warning / Amber
$COLOR_AMBER_BG    = RGB 255 251 235  # #FFFBEB - Amber Background
$COLOR_CRIMSON     = RGB 220 38 38    # #DC2626 - Reject / Red
$COLOR_CRIMSON_BG  = RGB 254 242 242  # #FEF2F2 - Red Background
$COLOR_PURPLE      = RGB 124 58 237   # #7C3AED - Mobile Theme
$COLOR_PURPLE_BG   = RGB 245 243 255  # #F5F3FF - Purple Background
$COLOR_BLUE_CMD    = RGB 37 99 235    # #2563EB - PC Theme
$COLOR_BLUE_BG     = RGB 239 246 255  # #EFF6FF - Blue Background

# PowerPoint COM Constants
$MSO_FALSE = 0
$MSO_TRUE  = -1
$PP_LAYOUT_BLANK = 12
$SHAPE_RECTANGLE = 1
$SHAPE_ROUNDED_RECT = 5
$TEXT_HORIZONTAL = 1

Write-Host "Initializing Microsoft PowerPoint COM..."
$ppt = New-Object -ComObject PowerPoint.Application
$pres = $ppt.Presentations.Add($MSO_FALSE) # Headless

# CRITICAL FIX: Explicitly set 960 x 540 pt (13.333 x 7.5 in standard 16:9 widescreen)
$pres.PageSetup.SlideWidth = 960
$pres.PageSetup.SlideHeight = 540
Write-Host "Slide Canvas Size confirmed: Width=$($pres.PageSetup.SlideWidth), Height=$($pres.PageSetup.SlideHeight)"

function Add-Header($slide, $badgeText, $titleText, $subtitleText) {
    # Category badge pill
    $badge = $slide.Shapes.AddShape($SHAPE_ROUNDED_RECT, 40, 20, 190, 18)
    $badge.Fill.Solid()
    $badge.Fill.ForeColor.RGB = $COLOR_SKY_LIGHT
    $badge.Line.ForeColor.RGB = $COLOR_SKY_BLUE
    $badge.Line.Weight = 0.8
    $badge.TextFrame.TextRange.Text = $badgeText.ToUpper()
    $badge.TextFrame.TextRange.Font.Name = "Segoe UI"
    $badge.TextFrame.TextRange.Font.Size = 7.5
    $badge.TextFrame.TextRange.Font.Bold = $MSO_TRUE
    $badge.TextFrame.TextRange.Font.Color.RGB = $COLOR_SKY_BLUE
    $badge.TextFrame.MarginLeft = 4
    $badge.TextFrame.MarginRight = 4
    $badge.TextFrame.MarginTop = 1
    $badge.TextFrame.MarginBottom = 1

    # Title & Subtitle text box
    $tb = $slide.Shapes.AddTextbox($TEXT_HORIZONTAL, 40, 42, 880, 44)
    $tb.TextFrame.MarginLeft = 0
    $tb.TextFrame.MarginRight = 0
    $tb.TextFrame.MarginTop = 0
    $tb.TextFrame.MarginBottom = 0

    $pTitle = $tb.TextFrame.TextRange.Paragraphs(1)
    $pTitle.Text = $titleText
    $pTitle.Font.Name = "Segoe UI"
    $pTitle.Font.Size = 17
    $pTitle.Font.Bold = $MSO_TRUE
    $pTitle.Font.Color.RGB = $COLOR_NAVY_DARK

    $pSub = $tb.TextFrame.TextRange.InsertAfter("`r`n" + $subtitleText)
    $pSub.Font.Name = "Segoe UI"
    $pSub.Font.Size = 9.5
    $pSub.Font.Bold = $MSO_FALSE
    $pSub.Font.Color.RGB = $COLOR_SLATE_MUTED

    # Header Divider Line
    $line = $slide.Shapes.AddLine(40, 92, 920, 92)
    $line.Line.ForeColor.RGB = $COLOR_SLATE_BORDER
    $line.Line.Weight = 0.8
}

function Add-Footer($slide, $slideNum, $totalSlides) {
    $fLine = $slide.Shapes.AddLine(40, 505, 920, 505)
    $fLine.Line.ForeColor.RGB = $COLOR_SLATE_BORDER
    $fLine.Line.Weight = 0.8

    $ftb = $slide.Shapes.AddTextbox($TEXT_HORIZONTAL, 40, 510, 700, 18)
    $ftb.TextFrame.MarginLeft = 0
    $ftb.TextFrame.MarginRight = 0
    $ftb.TextFrame.MarginTop = 0
    $ftb.TextFrame.MarginBottom = 0

    $txt = "CHERRY PRECISION PRODUCTS   |   CHERRY SPC CLOUD ECOSYSTEM   |   SOP-QC-CLOUD-002 REV 3.0"
    $ftb.TextFrame.TextRange.Text = $txt
    $ftb.TextFrame.TextRange.Font.Name = "Segoe UI"
    $ftb.TextFrame.TextRange.Font.Size = 7.5
    $ftb.TextFrame.TextRange.Font.Color.RGB = $COLOR_SLATE_MUTED

    # Page number box right aligned
    $ptb = $slide.Shapes.AddTextbox($TEXT_HORIZONTAL, 760, 510, 160, 18)
    $ptb.TextFrame.MarginRight = 0
    $ptb.TextFrame.MarginTop = 0
    $ptb.TextFrame.MarginBottom = 0
    $ptb.TextFrame.TextRange.Text = "Slide $slideNum of $totalSlides"
    $ptb.TextFrame.TextRange.Font.Name = "Segoe UI"
    $ptb.TextFrame.TextRange.Font.Size = 7.5
    $ptb.TextFrame.TextRange.Font.Bold = $MSO_TRUE
    $ptb.TextFrame.TextRange.Font.Color.RGB = $COLOR_SKY_BLUE
    $ptb.TextFrame.TextRange.ParagraphFormat.Alignment = 3 # Right
}

function Add-Card($slide, $left, $top, $width, $height, $title, $items, $accentColor, $bgColor) {
    # Outer box
    $box = $slide.Shapes.AddShape($SHAPE_ROUNDED_RECT, $left, $top, $width, $height)
    $box.Fill.Solid()
    $box.Fill.ForeColor.RGB = $bgColor
    $box.Line.ForeColor.RGB = $COLOR_SLATE_BORDER
    $box.Line.Weight = 0.8

    # Accent left strip
    $strip = $slide.Shapes.AddShape($SHAPE_RECTANGLE, $left, $top + 5, 4, $height - 10)
    $strip.Fill.Solid()
    $strip.Fill.ForeColor.RGB = $accentColor
    $strip.Line.Visible = $MSO_FALSE

    # Text container
    $tb = $slide.Shapes.AddTextbox($TEXT_HORIZONTAL, $left + 12, $top + 6, $width - 20, $height - 12)
    $tb.TextFrame.MarginLeft = 0
    $tb.TextFrame.MarginRight = 0
    $tb.TextFrame.MarginTop = 0
    $tb.TextFrame.MarginBottom = 0
    $tb.TextFrame.WordWrap = $MSO_TRUE

    $pTitle = $tb.TextFrame.TextRange.Paragraphs(1)
    $pTitle.Text = $title
    $pTitle.Font.Name = "Segoe UI"
    $pTitle.Font.Size = 10.5
    $pTitle.Font.Bold = $MSO_TRUE
    $pTitle.Font.Color.RGB = $accentColor

    foreach ($item in $items) {
        $p = $tb.TextFrame.TextRange.InsertAfter("`r`n*  " + $item)
        $p.Font.Name = "Segoe UI"
        $p.Font.Size = 8
        $p.Font.Bold = $MSO_FALSE
        $p.Font.Color.RGB = $COLOR_SLATE_DARK
    }
}

# ==============================================================================
# SLIDE 1: COVER SLIDE
# ==============================================================================
Write-Host "Generating Slide 1: Cover..."
$s1 = $pres.Slides.Add(1, $PP_LAYOUT_BLANK)

# Dark navy background
$bg1 = $s1.Shapes.AddShape($SHAPE_RECTANGLE, 0, 0, 960, 540)
$bg1.Fill.Solid()
$bg1.Fill.ForeColor.RGB = $COLOR_NAVY_DARK
$bg1.Line.Visible = $MSO_FALSE

# Top accent bar
$topBar = $s1.Shapes.AddShape($SHAPE_RECTANGLE, 0, 0, 960, 5)
$topBar.Fill.Solid()
$topBar.Fill.ForeColor.RGB = $COLOR_SKY_BLUE
$topBar.Line.Visible = $MSO_FALSE

# Logo or Brand Tag
$brand = $s1.Shapes.AddTextbox($TEXT_HORIZONTAL, 60, 45, 840, 25)
$brand.TextFrame.TextRange.Text = "CHERRY PRECISION PRODUCTS   |   ENTERPRISE QUALITY METROLOGY"
$brand.TextFrame.TextRange.Font.Name = "Segoe UI"
$brand.TextFrame.TextRange.Font.Size = 9.5
$brand.TextFrame.TextRange.Font.Bold = $MSO_TRUE
$brand.TextFrame.TextRange.Font.Color.RGB = RGB 56 189 248 # Sky 400

# Main Title
$tbox1 = $s1.Shapes.AddTextbox($TEXT_HORIZONTAL, 60, 85, 840, 130)
$tbox1.TextFrame.WordWrap = $MSO_TRUE
$p1 = $tbox1.TextFrame.TextRange.Paragraphs(1)
$p1.Text = "CHERRY SPC CLOUD PLATFORM"
$p1.Font.Name = "Segoe UI"
$p1.Font.Size = 32
$p1.Font.Bold = $MSO_TRUE
$p1.Font.Color.RGB = $COLOR_WHITE

$p2 = $tbox1.TextFrame.TextRange.InsertAfter("`r`nPC Cloud Workstation & Mobile Cloud Application: Comprehensive Operational SOP & Exclusive Feature Architecture")
$p2.Font.Name = "Segoe UI"
$p2.Font.Size = 12.5
$p2.Font.Bold = $MSO_FALSE
$p2.Font.Color.RGB = RGB 148 163 184 # Slate 300

# 3 Feature Pills on Cover
$pills = @(
    @{Title="PC CLOUD COMMAND CENTER"; Sub="Multi-Station Fleet Overview, Plant Masters & Deep SPC"; Color=$COLOR_BLUE_CMD},
    @{Title="MOBILE CLOUD FLEET SUITE"; Sub="Handheld Live Gauge Dial, 24/7 Scrap Push Alarms"; Color=$COLOR_PURPLE},
    @{Title="ZERO DATA LOSS INGESTION"; Sub="Single 4G Dongle LAN Offline + Firebase Cloud Core"; Color=$COLOR_EMERALD}
)
$pLeft = 60
foreach ($pl in $pills) {
    $pCard = $s1.Shapes.AddShape($SHAPE_ROUNDED_RECT, $pLeft, 245, 260, 95)
    $pCard.Fill.Solid()
    $pCard.Fill.ForeColor.RGB = RGB 30 41 59 # Slate 800
    $pCard.Line.ForeColor.RGB = RGB 51 65 85
    $pCard.Line.Weight = 0.8

    $pStrip = $s1.Shapes.AddShape($SHAPE_RECTANGLE, $pLeft, 250, 4, 85)
    $pStrip.Fill.Solid()
    $pStrip.Fill.ForeColor.RGB = $pl.Color
    $pStrip.Line.Visible = $MSO_FALSE

    $pt = $s1.Shapes.AddTextbox($TEXT_HORIZONTAL, $pLeft + 12, 252, 238, 80)
    $pt.TextFrame.WordWrap = $MSO_TRUE
    $pt.TextFrame.TextRange.Text = $pl.Title
    $pt.TextFrame.TextRange.Font.Name = "Segoe UI"
    $pt.TextFrame.TextRange.Font.Size = 10
    $pt.TextFrame.TextRange.Font.Bold = $MSO_TRUE
    $pt.TextFrame.TextRange.Font.Color.RGB = $pl.Color

    $pts = $pt.TextFrame.TextRange.InsertAfter("`r`n" + $pl.Sub)
    $pts.Font.Name = "Segoe UI"
    $pts.Font.Size = 8
    $pts.Font.Bold = $MSO_FALSE
    $pts.Font.Color.RGB = RGB 203 213 225

    $pLeft += 290
}

# Metadata block at bottom
$mb = $s1.Shapes.AddShape($SHAPE_ROUNDED_RECT, 60, 370, 840, 75)
$mb.Fill.Solid()
$mb.Fill.ForeColor.RGB = RGB 15 23 42
$mb.Line.ForeColor.RGB = RGB 51 65 85
$mb.Line.Weight = 0.8

$mt = $s1.Shapes.AddTextbox($TEXT_HORIZONTAL, 75, 378, 810, 60)
$mt.TextFrame.WordWrap = $MSO_TRUE
$mt.TextFrame.TextRange.Text = "DOCUMENT IDENTIFIER: SOP-QC-CLOUD-002   |   REVISION: v3.0 (Enterprise)   |   EFFECTIVE DATE: 21-NOV-2026"
$mt.TextFrame.TextRange.Font.Name = "Segoe UI"
$mt.TextFrame.TextRange.Font.Size = 8.5
$mt.TextFrame.TextRange.Font.Bold = $MSO_TRUE
$mt.TextFrame.TextRange.Font.Color.RGB = RGB 56 189 248

$mts = $mt.TextFrame.TextRange.InsertAfter("`r`nCompliance Standards: ISO 9001:2015 Clause 9.1 & IATF 16949 Metrology Infrastructure   |   Internal QA & Factory Deployment")
$mts.Font.Name = "Segoe UI"
$mts.Font.Size = 7.5
$mts.Font.Bold = $MSO_FALSE
$mts.Font.Color.RGB = RGB 148 163 184


# ==============================================================================
# SLIDE 2: DUAL-PLATFORM VISION & STRATEGIC DIVISION
# ==============================================================================
Write-Host "Generating Slide 2: Ecosystem Architecture..."
$s2 = $pres.Slides.Add(2, $PP_LAYOUT_BLANK)
Add-Header $s2 "ECOSYSTEM VISION" "Strategic Division of Labor: PC Cloud vs. Mobile Cloud" "Purpose-built interfaces designed for specialized roles: central quality governance vs machine-side mobility"
Add-Footer $s2 2 12

$pcPillItems = @(
    "Target Users: Quality Heads, Metrology Engineers, Plant General Managers.",
    "Optimization: High-density multi-monitor command center display (1080p / 4K UHD).",
    "Primary Role: Centralized factory fleet oversight across all CNC machining cells.",
    "Exclusive Power: Full CRUD Plant Masters (Parts, Machines, Operators) & Shift Schedule Commit.",
    "Deep Analytics: Interactive SPC Expand Modal, Gaussian Bell Curve & Western Electric Rules."
)
Add-Card $s2 40 105 425 230 "PC CLOUD WORKSTATION (Quality Command Center)" $pcPillItems $COLOR_BLUE_CMD $COLOR_BLUE_BG

$mobPillItems = @(
    "Target Users: Shift Supervisors, Machine Operators, Roaming Metrology Auditors.",
    "Optimization: Handheld Android touch interface (Smartphones & Rugged Shopfloor Tablets).",
    "Primary Role: Real-time machine-side inspection monitoring and immediate scrap intervention.",
    "Exclusive Power: Native 24/7 Android Background Service (PlantMonitorService.java).",
    "Audible & Haptic Alarms: Immediate chime and vibration alert on REJECT or REWORK parts.",
    "Analog Visual Feedback: Interactive SVG Live Needle Gauge Dial with colored tolerance arcs."
)
Add-Card $s2 495 105 425 230 "MOBILE CLOUD APPLICATION (Handheld Fleet Suite)" $mobPillItems $COLOR_PURPLE $COLOR_PURPLE_BG

# Bottom Synthesis Banner
$synCard = $s2.Shapes.AddShape($SHAPE_ROUNDED_RECT, 40, 350, 880, 135)
$synCard.Fill.Solid()
$synCard.Fill.ForeColor.RGB = $COLOR_SLATE_LIGHT
$synCard.Line.ForeColor.RGB = $COLOR_SKY_BLUE
$synCard.Line.Weight = 1

$synTb = $s2.Shapes.AddTextbox($TEXT_HORIZONTAL, 55, 358, 850, 115)
$synTb.TextFrame.WordWrap = $MSO_TRUE
$synTb.TextFrame.TextRange.Text = "SHARED ARCHITECTURAL BACKBONE: GOOGLE FIREBASE REALTIME PIPELINE"
$synTb.TextFrame.TextRange.Font.Name = "Segoe UI"
$synTb.TextFrame.TextRange.Font.Size = 10
$synTb.TextFrame.TextRange.Font.Bold = $MSO_TRUE
$synTb.TextFrame.TextRange.Font.Color.RGB = $COLOR_SKY_BLUE

$synSub = $synTb.TextFrame.TextRange.InsertAfter("`r`nBoth platforms consume identical sub-second telemetry streams broadcast from shopfloor ESP32 gateways. Changes to component limits or shift hours made on the PC Cloud automatically replicate to all mobile supervisors in real time. Conversely, inspection results and scrap alerts triggered on the shopfloor appear on PC command screens in under 300 ms.")
$synSub.Font.Name = "Segoe UI"
$synSub.Font.Size = 8
$synSub.Font.Color.RGB = $COLOR_SLATE_DARK


# ==============================================================================
# SLIDE 3: END-TO-END CLOUD INGESTION PIPELINE
# ==============================================================================
Write-Host "Generating Slide 3: Ingestion Pipeline..."
$s3 = $pres.Slides.Add(3, $PP_LAYOUT_BLANK)
Add-Header $s3 "INGESTION PIPELINE" "Sub-Second Ingestion: Machine Gauge to Global Cloud" "Non-blocking FreeRTOS architecture guarantees zero shopfloor delay and zero data loss"
Add-Footer $s3 3 12

$step1 = @(
    "Source: Air Gauge / LVDT Probe.",
    "Protocol: UART2 Serial @ 9600 baud.",
    "Format: 59-byte fixed ASCII frame.",
    "Trigger: Foot pedal / automated clamp.",
    "Latency: < 10 ms hardware capture."
)
Add-Card $s3 40 105 205 230 "1. GAUGE CAPTURE" $step1 $COLOR_NAVY_DARK $COLOR_SLATE_LIGHT

$step2 = @(
    "Hardware: Dual-Core ESP32.",
    "Core 1: High-priority UART & TCP.",
    "Core 0: Async FreeRTOS Cloud Task.",
    "Buffer: LittleFS Flash Queue.",
    "Capacity: Up to 20,000 readings stored."
)
Add-Card $s3 265 105 205 230 "2. SLAVE BUFFER" $step2 $COLOR_BLUE_CMD $COLOR_BLUE_BG

$step3 = @(
    "Cloud: Firebase Realtime DB.",
    "Protocol: REST HTTPS / WebSockets.",
    "Format: RFC 8259 Compliant JSON.",
    "Dual Types: 'reading_str' & 'val'.",
    "Security: Firebase Database Auth Rules."
)
Add-Card $s3 490 105 205 230 "3. CLOUD INGESTION" $step3 $COLOR_SKY_BLUE $COLOR_SKY_LIGHT

$step4 = @(
    "PC: Multi-Station Live Cards.",
    "Mobile: Native Push & Dial Gauge.",
    "Broadcast: /latest_reading & /alert.",
    "History: Permanent /measurements log.",
    "Global Latency: 150 - 350 ms."
)
Add-Card $s3 715 105 205 230 "4. REAL-TIME FANOUT" $step4 $COLOR_PURPLE $COLOR_PURPLE_BG

# Bottom Note on JSON Serialization
$jsonBox = $s3.Shapes.AddShape($SHAPE_ROUNDED_RECT, 40, 350, 880, 135)
$jsonBox.Fill.Solid()
$jsonBox.Fill.ForeColor.RGB = $COLOR_EMERALD_BG
$jsonBox.Line.ForeColor.RGB = $COLOR_EMERALD
$jsonBox.Line.Weight = 1

$jt = $s3.Shapes.AddTextbox($TEXT_HORIZONTAL, 55, 358, 850, 115)
$jt.TextFrame.WordWrap = $MSO_TRUE
$jt.TextFrame.TextRange.Text = "METROLOGICAL PRECISION: DUAL STRING & FLOAT SERIALIZATION (RFC 8259)"
$jt.TextFrame.TextRange.Font.Name = "Segoe UI"
$jt.TextFrame.TextRange.Font.Size = 10
$jt.TextFrame.TextRange.Font.Bold = $MSO_TRUE
$jt.TextFrame.TextRange.Font.Color.RGB = RGB 4 120 87

$jts = $jt.TextFrame.TextRange.InsertAfter("`r`nStandard JSON numerical parsers crash or truncate leading zeroes (e.g., '026.0307'). The ESP32 firmware dual-serializes every dimension: providing reading_str: '026.0307' for verbatim metrological fidelity and reading_val: 26.0307 as an IEEE 754 float for mathematical SPC charts. Background HTTPS tasks execute on Core 0 without blocking Core 1 local TCP inspection.")
$jts.Font.Name = "Segoe UI"
$jts.Font.Size = 8
$jts.Font.Color.RGB = $COLOR_SLATE_DARK


# ==============================================================================
# SLIDE 4: PC CLOUD - FLEET COMMAND CENTER
# ==============================================================================
Write-Host "Generating Slide 4: PC Command Center..."
$s4 = $pres.Slides.Add(4, $PP_LAYOUT_BLANK)
Add-Header $s4 "PC CLOUD WORKSTATION" "Factory-Wide Fleet Overview & Multi-Station Telemetry" "Continuous real-time visibility into all CNC stations, production counts, and quality yields"
Add-Footer $s4 4 12

$pc1 = @(
    "Live Production Counters: Total Inspected, Accepted, Rejected, and Rework.",
    "Factory Yield %: Instant aggregate acceptance rate calculation.",
    "Visual Highlighting: Green (Pass), Red (Scrap), and Amber (Rework) banners."
)
Add-Card $s4 40 105 425 180 "LIVE PRODUCTION YIELD BANNER" $pc1 $COLOR_EMERALD $COLOR_EMERALD_BG

$pc2 = @(
    "High-Density Cards: Dedicated telemetry panels for AG-01, AG-02 up to AG-08.",
    "Real-Time Readout: Current dimensional value, nominal target, and tolerance bar.",
    "Drift Visualization: Arrow indicators showing process trend toward USL or LSL."
)
Add-Card $s4 495 105 425 180 "MULTI-STATION FLEET GRID" $pc2 $COLOR_BLUE_CMD $COLOR_BLUE_BG

$pc3 = @(
    "Active (Green): Machine producing parts within standard operating window.",
    "Inactive (Slate): Machine idle exceeding configured threshold (1m to 30m).",
    "On Break (Amber): Machine paused during scheduled lunch or tea windows.",
    "Off-Shift (Purple): Station operating outside active factory shift schedule.",
    "Non-Operational (Red): Scheduled downtime (No Production, Service, Others)."
)
Add-Card $s4 40 300 425 185 "COLOR-CODED STATION STATUS BADGES" $pc3 $COLOR_AMBER $COLOR_AMBER_BG

$pc4 = @(
    "Chronological Stream: Centralized stream of all inspected parts plant-wide.",
    "Component & Machine Tagging: Instantly identifies CNC ID and part drawing.",
    "Out-of-Spec Highlighting: Scrap parts instantly framed with warning borders.",
    "Audit Trail: Permanent chronological log supporting ISO metrology standards."
)
Add-Card $s4 495 300 425 185 "GLOBAL REAL-TIME INSPECTION FEED" $pc4 $COLOR_NAVY_DARK $COLOR_SLATE_LIGHT


# ==============================================================================
# SLIDE 5: PC CLOUD - ADVANCED SPC MATHEMATICS
# ==============================================================================
Write-Host "Generating Slide 5: PC SPC Suite..."
$s5 = $pres.Slides.Add(5, $PP_LAYOUT_BLANK)
Add-Header $s5 "PC CLOUD EXCLUSIVE" "Advanced SPC Mathematics & Deep Metrology Analytics" "Interactive statistical process control suite with real-time capability calculation and trend detection"
Add-Footer $s5 5 12

$spc1 = @(
    "Interactive Modal: Expands high-density control charts to full-screen view.",
    "Multi-Subgroup Pan & Zoom: Smooth touch/mouse navigation across 5,000+ points.",
    "Data Table Sync: Clicking any point displays timestamp, operator, and raw value."
)
Add-Card $s5 40 105 425 180 "INTERACTIVE SPC EXPAND MODAL" $spc1 $COLOR_BLUE_CMD $COLOR_BLUE_BG

$spc2 = @(
    "Frequency Distribution: Dynamic binning of dimensional measurement samples.",
    "Gaussian Curve Superimposition: Real-time normal distribution bell curve overlay.",
    "Nominal Centering: Visual indication of mean shift relative to engineering drawing."
)
Add-Card $s5 495 105 425 180 "GAUSSIAN NORMAL CURVE OVERLAY" $spc2 $COLOR_PURPLE $COLOR_PURPLE_BG

$spc3 = @(
    "Process Capability: Real-time calculation of Cp and Cpk capability indices.",
    "Process Performance: Long-term Pp and Ppk computation across historical shifts.",
    "Dynamic Statistical Limits: Mean (X-bar), 3-Sigma Upper (UCL) and Lower (LCL) limits."
)
Add-Card $s5 40 300 425 185 "COMPREHENSIVE CAPABILITY INDICES" $spc3 $COLOR_EMERALD $COLOR_EMERALD_BG

$spc4 = @(
    "Rule 1 (Out of Limits): 1 point beyond Zone A (> 3-sigma from centerline).",
    "Rule 2 (Zone A Bias): 2 out of 3 consecutive points in Zone A or beyond.",
    "Rule 3 (Zone B Bias): 4 out of 5 consecutive points in Zone B or beyond.",
    "Rule 4 (Systematic Runs): 8 consecutive points on one side of centerline.",
    "Early Tool Wear Detection: Identifies progressive tool drift before scrap occurs."
)
Add-Card $s5 495 300 425 185 "WESTERN ELECTRIC TREND DETECTION" $spc4 $COLOR_CRIMSON $COLOR_CRIMSON_BG


# ==============================================================================
# SLIDE 6: PC CLOUD - PLANT GOVERNANCE & BREAK EXCLUSIONS
# ==============================================================================
Write-Host "Generating Slide 6: Plant Governance..."
$s6 = $pres.Slides.Add(6, $PP_LAYOUT_BLANK)
Add-Header $s6 "PC CLOUD EXCLUSIVE" "Plant Governance, Shift Schedules & Break Exclusions" "Centralized control over drawing tolerances, production shifts, and accurate downtime tracking"
Add-Footer $s6 6 12

$gov1 = @(
    "Component Masters: Nominal target, USL, LSL, and warning zone offsets.",
    "Machine Masters: CNC machine identifiers, bay numbers, and tooling stations.",
    "Operator Masters: Operator badge IDs, authorized shifts, and skill grades.",
    "Cloud Sync: Editing a master automatically pushes to all mobile devices."
)
Add-Card $s6 40 105 425 180 "PLANT MASTERS FULL CRUD MANAGEMENT" $gov1 $COLOR_BLUE_CMD $COLOR_BLUE_BG

$gov2 = @(
    "Flexible Shift Models: 1 Shift (General), 2 Shifts (12h), or 3 Shifts (8h).",
    "Safety Draft Mode: Selecting a preset updates the preview screen only.",
    "Explicit Commit: Changes commit to cloud only upon clicking 'Save Shift Timings'.",
    "Off-Shift State: Stations automatically pause timers outside scheduled hours."
)
Add-Card $s6 495 105 425 180 "SHIFT SCHEDULE DRAFT & COMMIT" $gov2 $COLOR_PURPLE $COLOR_PURPLE_BG

$gov3 = @(
    "Break Windows: Morning Tea (10:15-10:30), Lunch (13:00-13:45), Evening Tea.",
    "Status Display: Stations display 'On Break (Break Name)' during windows.",
    "Idle Timer Exclusion: Break durations are strictly excluded from idle counters.",
    "Preserves True OEE: Eliminates false downtime alarms during scheduled breaks."
)
Add-Card $s6 40 300 425 185 "SCHEDULED BREAK IDLE EXCLUSION" $gov3 $COLOR_AMBER $COLOR_AMBER_BG

$gov4 = @(
    "Standardized Reasons: 1. No Production, 2. Service, 3. Others.",
    "Mandatory Remarks: 'Others' requires mandatory operator description.",
    "Detailed Audit Table: Station name, downtime duration, reason, and notes.",
    "Admin Mobile Whitelist: Restricts mobile access to authorized supervisor UUIDs."
)
Add-Card $s6 495 300 425 185 "INACTIVITY GOVERNANCE & REASON CODES" $gov4 $COLOR_NAVY_DARK $COLOR_SLATE_LIGHT


# ==============================================================================
# SLIDE 7: MOBILE CLOUD - HANDHELD MOBILITY SUITE
# ==============================================================================
Write-Host "Generating Slide 7: Mobile Cloud..."
$s7 = $pres.Slides.Add(7, $PP_LAYOUT_BLANK)
Add-Header $s7 "MOBILE CLOUD EXCLUSIVE" "Handheld Shopfloor Mobility & Live Gauge Dial" "Machine-side inspection feedback, real-time analog dials, and instant shift reporting"
Add-Footer $s7 7 12

$mob1 = @(
    "Analog-Style Visualization: High-precision SVG live needle gauge dial.",
    "Colored Tolerance Arcs: Green (In-Spec), Yellow (Warning), Red (Out-of-Spec).",
    "Centering Feedback: Instant visual indication whether part is centered on nominal.",
    "Sub-Second Response: Needle animates instantaneously with incoming inspection."
)
Add-Card $s7 40 105 425 180 "ANALOG-STYLE SVG LIVE GAUGE DIAL" $mob1 $COLOR_PURPLE $COLOR_PURPLE_BG

$mob2 = @(
    "Machine-Side Audits: Inspect specific CNC spindles directly at the shopfloor.",
    "Drill-Down Telemetry: View sub-second trend charts and recent component runs.",
    "Touch Navigation: Smooth swipe gestures between stations AG-01 to AG-08.",
    "Shopfloor Ergonomics: High-contrast interface readable in factory lighting."
)
Add-Card $s7 495 105 425 180 "STATION DETAIL DRILL-DOWN" $mob2 $COLOR_BLUE_CMD $COLOR_BLUE_BG

$mob3 = @(
    "Shift-Filtered KPIs: Total parts, accepted count, reject count, and yield %.",
    "Production Handover: Rapid yield verification during shift change meetings.",
    "One-Tap CSV Export: Exports inspection logs to mobile storage for email/messaging.",
    "Supervisor Sign-Off: Instant validation of batch quality before machine release."
)
Add-Card $s7 40 300 425 185 "SHIFT PRODUCTION REPORTS & CSV EXPORT" $mob3 $COLOR_EMERALD $COLOR_EMERALD_BG

$mob4 = @(
    "Dual Color Themes: High-contrast Dark Mode and clean Light Mode.",
    "Glove-Friendly Touch Targets: Generous button sizes for industrial touch use.",
    "Offline Notification Pill: Instantly alerts operator if Wi-Fi signal drops.",
    "Battery Conscious: Low-overhead rendering engine optimized for 12-hour shifts."
)
Add-Card $s7 495 300 425 185 "TOUCH-OPTIMIZED INDUSTRIAL UX" $mob4 $COLOR_NAVY_DARK $COLOR_SLATE_LIGHT


# ==============================================================================
# SLIDE 8: MOBILE CLOUD - 24/7 BACKGROUND ALERTS
# ==============================================================================
Write-Host "Generating Slide 8: Mobile Background Alerts..."
$s8 = $pres.Slides.Add(8, $PP_LAYOUT_BLANK)
Add-Header $s8 "MOBILE CLOUD EXCLUSIVE" "24/7 Native Background Push & Scrap Alarms" "Continuous shopfloor surveillance alerting supervisors to scrap even when the screen is locked"
Add-Footer $s8 8 12

$al1 = @(
    "Service Class: PlantMonitorService.java (Android Foreground Service).",
    "Continuous Operation: Runs 24/7 in background with persistent notification tray icon.",
    "Screen-Off Monitoring: Maintains active cloud socket even during phone sleep.",
    "Ultra-Low Overhead: Minimal CPU utilization preserving device battery life."
)
Add-Card $s8 40 105 425 180 "ANDROID NATIVE FOREGROUND SERVICE" $al1 $COLOR_PURPLE $COLOR_PURPLE_BG

$al2 = @(
    "Receiver Class: BootReceiver.java listening for RECEIVE_BOOT_COMPLETED.",
    "Zero Manual Effort: Monitoring restarts automatically whenever the phone powers on.",
    "Tamper-Resistant: Service persists across app closures and memory cleanups.",
    "Plant Continuity: Ensures supervisors never miss alarms due to phone reboots."
)
Add-Card $s8 495 105 425 180 "AUTO-BOOT PERSISTENCE ENGINE" $al2 $COLOR_BLUE_CMD $COLOR_BLUE_BG

$al3 = @(
    "Instant Trigger: Fires within < 200 ms of an out-of-spec measurement POST.",
    "Multi-Sensory Alert: Combines high-frequency audio chime with custom vibration pattern.",
    "Factory Noise Penetration: Designed specifically to cut through noisy CNC shopfloors.",
    "Color-Coded Heads-Up: Urgent red heads-up banner displaying machine ID and defect."
)
Add-Card $s8 40 300 425 185 "AUDIBLE & HAPTIC SCRAP ALARMS" $al3 $COLOR_CRIMSON $COLOR_CRIMSON_BG

$al4 = @(
    "Android Doze Mode Bypass: Prevents Android OS from pausing background sync.",
    "Mandatory Setup: Set Battery Optimization to 'Unrestricted' in App Settings.",
    "Dedicated Channel: Android 8.0+ High-Priority Notification Channel.",
    "Verified Reliability: 100% alarm delivery across 12-hour production shifts."
)
Add-Card $s8 495 300 425 185 "BATTERY OPTIMIZATION EXEMPTION" $al4 $COLOR_AMBER $COLOR_AMBER_BG


# ==============================================================================
# SLIDE 9: MOBILE CLOUD - SECURITY & TECHNICIAN RECOVERY
# ==============================================================================
Write-Host "Generating Slide 9: Security & Technician Reset..."
$s9 = $pres.Slides.Add(9, $PP_LAYOUT_BLANK)
Add-Header $s9 "MOBILE CLOUD EXCLUSIVE" "Security, Onboarding & Technician Recovery Protocol" "Enterprise multi-stage registration wizard and two-stage technician authorization for password reset"
Add-Footer $s9 9 12

$sec1 = @(
    "Step 1 (Cherry Verification): Master factory authorization credentials.",
    "Step 2 (Organization Details): Company name, plant unit, and site allocation.",
    "Step 3 (Account Setup): Administrator email and encrypted password creation.",
    "Step 4 (Role Assignment): Selection of Administrator or Restricted Operator role."
)
Add-Card $s9 40 105 425 180 "4-STEP REGISTRATION WIZARD" $sec1 $COLOR_BLUE_CMD $COLOR_BLUE_BG

$sec2 = @(
    "Administrator Role: Full permissions for tolerances, shift timings, and masters.",
    "Operator Role: Restricted view-only access to live dials, cards, and reports.",
    "Configuration Protection: Critical settings tabs locked behind admin PIN.",
    "Session Integrity: Prevents unauthorized parameter tampering on shopfloor devices."
)
Add-Card $s9 495 105 425 180 "ROLE-BASED ACCESS CONTROL (RBAC)" $sec2 $COLOR_PURPLE $COLOR_PURPLE_BG

$sec3 = @(
    "Professional Placement: Positioned directly below password input box.",
    "Authorized Service IDs: CHERRY-SVC-001 through CHERRY-SVC-010.",
    "Tier 1 Support (SVC-001 to 005): Accredited field service technicians.",
    "Tier 2 Support (SVC-006 to 010): Senior metrology application specialists.",
    "Master Emergency Override: Dedicated factory recovery credentials."
)
Add-Card $s9 40 300 425 185 "10 AUTHORIZED TECHNICIAN IDS" $sec3 $COLOR_EMERALD $COLOR_EMERALD_BG

$sec4 = @(
    "Stage 1 (Technician Sign-Off): Verifies authorized Cherry Service ID and password.",
    "Stage 2 (Credential Update): Prompts for registered Email ID and new password.",
    "Cryptographic Hashing: Secure SHA-256 client hashing before storage.",
    "Cloud Sync: Updates local device database and syncs instantly to Firebase."
)
Add-Card $s9 495 300 425 185 "TWO-STAGE PASSWORD RESET WORKFLOW" $sec4 $COLOR_NAVY_DARK $COLOR_SLATE_LIGHT


# ==============================================================================
# SLIDE 10: EXCLUSIVE FEATURES MATRIX TABLE
# ==============================================================================
Write-Host "Generating Slide 10: Exclusive Features Matrix..."
$s10 = $pres.Slides.Add(10, $PP_LAYOUT_BLANK)
Add-Header $s10 "EXCLUSIVE FEATURES MATRIX" "Side-by-Side Comparison: PC Cloud vs. Mobile Cloud" "Definitive division of capabilities between desktop command workstations and mobile field apps"
Add-Footer $s10 10 12

# Add Table (9 rows, 4 columns)
$tbl = $s10.Shapes.AddTable(9, 4, 40, 105, 880, 385)
$table = $tbl.Table

# Column widths: 130, 250, 250, 250
$table.Columns(1).Width = 130
$table.Columns(2).Width = 250
$table.Columns(3).Width = 250
$table.Columns(4).Width = 250

$headers = @("Capability Domain", "PC Cloud Workstation (Exclusive)", "Mobile Cloud App (Exclusive)", "Architectural Justification")
for ($c = 1; $c -le 4; $c++) {
    $cell = $table.Cell(1, $c)
    $cell.Shape.Fill.Solid()
    $cell.Shape.Fill.ForeColor.RGB = $COLOR_NAVY_DARK
    $cell.Shape.TextFrame.TextRange.Text = $headers[$c - 1]
    $cell.Shape.TextFrame.TextRange.Font.Name = "Segoe UI"
    $cell.Shape.TextFrame.TextRange.Font.Size = 8.5
    $cell.Shape.TextFrame.TextRange.Font.Bold = $MSO_TRUE
    $cell.Shape.TextFrame.TextRange.Font.Color.RGB = $COLOR_WHITE
    $cell.Shape.TextFrame.MarginLeft = 5
    $cell.Shape.TextFrame.MarginRight = 5
    $cell.Shape.TextFrame.MarginTop = 2
    $cell.Shape.TextFrame.MarginBottom = 2
}

$matrixData = @(
    @("Display Form Factor", "Multi-Monitor Desktop Display (1080p / 4K)", "Handheld Touch Interface (Android APK)", "PC for wide plant overview; Mobile for machine-side mobility."),
    @("Alert Engine", "In-App Drawer Notification + Audio Chime", "24/7 Foreground Service + Haptic Vibe", "Mobile wakes up sleeping phone and penetrates factory noise."),
    @("Gauge Visualization", "Sparklines & Linear Tolerance Deviation Bars", "Analog-Style SVG Live Gauge Needle Dial", "Mobile needle gives instantaneous visual feedback on part centering."),
    @("SPC Mathematics", "Interactive SPC Modal + Gaussian Bell Curve", "Summary Cpk KPI Cards & Trend Scroll", "PC handles deep mathematical root-cause investigation."),
    @("Plant Masters", "Full CRUD Management (Parts, Machines, Operators)", "View-Only Whitelist for Mobile Operators", "Prevents unauthorized tampering of engineering drawings on phones."),
    @("Shift Scheduling", "Draft Preset Preview & Commit + Break Exclusions", "Automated Cloud Configuration Sync", "Centralizes plant-wide shift governance from plant QA office."),
    @("Inactivity Audit", "Complete Inactive Station Data Log Table", "Real-Time Dynamic Status Badges", "PC maintains detailed downtime audit trail for Lean OEE reporting."),
    @("Security & Recovery", "Persistent Workstation Single-Sign-On", "4-Step Wizard + Technician Reset (10 IDs)", "Mobile handles multi-user devices and rapid field recovery.")
)

for ($r = 0; $r -lt $matrixData.Count; $r++) {
    $rowIdx = $r + 2
    $bgColor = if ($r % 2 -eq 0) { $COLOR_WHITE } else { $COLOR_SLATE_LIGHT }
    
    for ($c = 1; $c -le 4; $c++) {
        $cell = $table.Cell($rowIdx, $c)
        $cell.Shape.Fill.Solid()
        $cell.Shape.Fill.ForeColor.RGB = $bgColor
        $cell.Shape.TextFrame.TextRange.Text = $matrixData[$r][$c - 1]
        $cell.Shape.TextFrame.TextRange.Font.Name = "Segoe UI"
        $cell.Shape.TextFrame.TextRange.Font.Size = 7.5
        $cell.Shape.TextFrame.TextRange.Font.Color.RGB = $COLOR_SLATE_DARK
        $cell.Shape.TextFrame.MarginLeft = 5
        $cell.Shape.TextFrame.MarginRight = 5
        $cell.Shape.TextFrame.MarginTop = 2
        $cell.Shape.TextFrame.MarginBottom = 2
        
        # Bold exclusive highlights in cols 2 and 3
        if ($c -eq 2 -and ($r -eq 3 -or $r -eq 4 -or $r -eq 5 -or $r -eq 6)) {
            $cell.Shape.TextFrame.TextRange.Font.Bold = $MSO_TRUE
            $cell.Shape.TextFrame.TextRange.Font.Color.RGB = $COLOR_BLUE_CMD
        }
        if ($c -eq 3 -and ($r -eq 1 -or $r -eq 2 -or $r -eq 7)) {
            $cell.Shape.TextFrame.TextRange.Font.Bold = $MSO_TRUE
            $cell.Shape.TextFrame.TextRange.Font.Color.RGB = $COLOR_PURPLE
        }
        if ($c -eq 1) {
            $cell.Shape.TextFrame.TextRange.Font.Bold = $MSO_TRUE
        }
    }
}


# ==============================================================================
# SLIDE 11: SINGLE 4G DONGLE ARCHITECTURE & OFFLINE RESILIENCE
# ==============================================================================
Write-Host "Generating Slide 11: 4G Dongle & Resilience..."
$s11 = $pres.Slides.Add(11, $PP_LAYOUT_BLANK)
Add-Header $s11 "NETWORK RESILIENCE" "Single 4G Dongle: Offline Local + Cloud Simultaneous" "How a single 4G dongle guarantees 100% offline inspection continuity while streaming to the cloud"
Add-Footer $s11 11 12

$dg1 = @(
    "Local Intranet (LAN): Wi-Fi access point interconnects Slave, Master, and Mobile.",
    "Cellular Gateway (WAN): 4G SIM provides internet uplink to Firebase Cloud.",
    "AP Isolation Disabled: Allows peer-to-peer TCP communication between ESP32s.",
    "Single Device Economy: Eliminates need for costly industrial routers or LAN wiring."
)
Add-Card $s11 40 105 425 180 "SINGLE DONGLE DUAL ROLE (LAN + WAN)" $dg1 $COLOR_BLUE_CMD $COLOR_BLUE_BG

$dg2 = @(
    "Independent Link: Slave connects directly to Master over local TCP port 6000.",
    "Zero Internet Dependency: Operates even if 4G SIM runs out of data or tower signal drops.",
    "Guaranteed Metrology: Offline PC software (CHERRY_SPC.py) receives 100% of readings.",
    "Shopfloor Protection: Production lines never halt due to cellular network outages."
)
Add-Card $s11 495 105 425 180 "100% OFFLINE LOCAL PATH (FAIL-SAFE)" $dg2 $COLOR_EMERALD $COLOR_EMERALD_BG

$dg3 = @(
    "Concurrent Upload: When 4G data is active, Slave POSTs RFC 8259 JSON to Firebase.",
    "Background Core: FreeRTOS Core 0 executes HTTPS without slowing Core 1 gauge capture.",
    "Sub-Second Mobile Feed: Mobile cloud apps update within 150-350 ms across the world.",
    "Zero Operator Action: Firmware dynamically handles cloud availability."
)
Add-Card $s11 40 300 425 185 "SIMULTANEOUS CLOUD STREAMING" $dg3 $COLOR_PURPLE $COLOR_PURPLE_BG

$dg4 = @(
    "LittleFS Flash Buffer: Automatically queues up to 20,000 readings if connection drops.",
    "Auto-Reconnect Daemon: Exponential backoff Wi-Fi and HTTPS reconnect logic.",
    "Sequential Burst Sync: Streams queued readings in chronological order upon signal restore.",
    "Complete Data Integrity: Master USB log and Firebase Cloud remain 100% synchronized."
)
Add-Card $s11 495 300 425 185 "AUTOMATIC FLASH BUFFER & RECONNECT" $dg4 $COLOR_NAVY_DARK $COLOR_SLATE_LIGHT


# ==============================================================================
# SLIDE 12: EXECUTIVE SUMMARY & QUALITY ROADMAP
# ==============================================================================
Write-Host "Generating Slide 12: Executive Summary..."
$s12 = $pres.Slides.Add(12, $PP_LAYOUT_BLANK)
Add-Header $s12 "EXECUTIVE SUMMARY" "Quality Impact, Standards Compliance & Sign-Off" "Transforming manual shopfloor metrology into an intelligent, connected Industry 4.0 ecosystem"
Add-Footer $s12 12 12

$val1 = @(
    "Zero Metrology Data Loss: Dual-core local flash buffering + hybrid offline/cloud sync.",
    "40% Faster Scrap Response: Instant mobile haptic and sound alarms alert roaming supervisors.",
    "100% Centralized Governance: Central QA office governs all drawings, shifts, and masters.",
    "Elimination of False Downtime: Break exclusions ensure true, audited machine OEE."
)
Add-Card $s12 40 105 425 175 "QUANTIFIABLE METROLOGY BENEFITS" $val1 $COLOR_EMERALD $COLOR_EMERALD_BG

$val2 = @(
    "ISO 9001:2015 Clause 9.1: Conforms to monitoring, measurement, analysis & evaluation.",
    "IATF 16949 Section 7.1.5: Fulfills automotive metrological traceability requirements.",
    "Industry 4.0 Digital Shopfloor: Paperless, real-time connected manufacturing.",
    "Audit-Ready Records: Verbatim 59-byte string logs + RFC 8259 cloud audit trail."
)
Add-Card $s12 495 105 425 175 "STANDARDS & REGULATORY COMPLIANCE" $val2 $COLOR_BLUE_CMD $COLOR_BLUE_BG

# Sign-off box
$signCard = $s12.Shapes.AddShape($SHAPE_ROUNDED_RECT, 40, 295, 880, 190)
$signCard.Fill.Solid()
$signCard.Fill.ForeColor.RGB = $COLOR_SLATE_LIGHT
$signCard.Line.ForeColor.RGB = $COLOR_SLATE_BORDER
$signCard.Line.Weight = 0.8

$stb = $s12.Shapes.AddTextbox($TEXT_HORIZONTAL, 55, 305, 850, 45)
$stb.TextFrame.WordWrap = $MSO_TRUE

$stbTitle = $stb.TextFrame.TextRange.Paragraphs(1)
$stbTitle.Text = "OFFICIAL DOCUMENT APPROVAL & ENGINEERING AUTHORIZATION"
$stbTitle.Font.Name = "Segoe UI"
$stbTitle.Font.Size = 10
$stbTitle.Font.Bold = $MSO_TRUE
$stbTitle.Font.Color.RGB = $COLOR_NAVY_DARK

$stbBody = $stb.TextFrame.TextRange.InsertAfter("`r`nThis operational standard and executive architecture presentation have been reviewed, verified, and approved for plant-wide deployment across all Cherry Precision Products manufacturing units.")
$stbBody.Font.Name = "Segoe UI"
$stbBody.Font.Size = 8
$stbBody.Font.Color.RGB = $COLOR_SLATE_DARK

# 3 Sign-off Columns inside box
$signTbl = $s12.Shapes.AddTable(3, 3, 55, 355, 850, 115)
$sTable = $signTbl.Table
$sTable.Columns(1).Width = 283
$sTable.Columns(2).Width = 283
$sTable.Columns(3).Width = 284

$signTitles = @("Prepared By:", "Reviewed By:", "Approved By:")
$signRoles  = @("Cloud Systems Architect`r`nCherry Precision Products", "Quality Metrology Lead`r`nCherry Precision Products", "Director of Plant Operations`r`nCherry Precision Products")
$signDates  = @("Date: 21-Nov-2026", "Date: 21-Nov-2026", "Date: 21-Nov-2026")

for ($col = 1; $col -le 3; $col++) {
    $c1 = $sTable.Cell(1, $col)
    $c1.Shape.Fill.Solid()
    $c1.Shape.Fill.ForeColor.RGB = $COLOR_WHITE
    $c1.Shape.TextFrame.TextRange.Text = $signTitles[$col - 1]
    $c1.Shape.TextFrame.TextRange.Font.Name = "Segoe UI"
    $c1.Shape.TextFrame.TextRange.Font.Size = 8
    $c1.Shape.TextFrame.TextRange.Font.Bold = $MSO_TRUE
    $c1.Shape.TextFrame.TextRange.Font.Color.RGB = $COLOR_NAVY_DARK
    $c1.Shape.TextFrame.MarginLeft = 4
    $c1.Shape.TextFrame.MarginRight = 4
    $c1.Shape.TextFrame.MarginTop = 2
    $c1.Shape.TextFrame.MarginBottom = 1

    $c2 = $sTable.Cell(2, $col)
    $c2.Shape.Fill.Solid()
    $c2.Shape.Fill.ForeColor.RGB = $COLOR_WHITE
    $c2.Shape.TextFrame.TextRange.Text = $signRoles[$col - 1]
    $c2.Shape.TextFrame.TextRange.Font.Name = "Segoe UI"
    $c2.Shape.TextFrame.TextRange.Font.Size = 7.5
    $c2.Shape.TextFrame.TextRange.Font.Color.RGB = $COLOR_SLATE_DARK
    $c2.Shape.TextFrame.MarginLeft = 4
    $c2.Shape.TextFrame.MarginRight = 4
    $c2.Shape.TextFrame.MarginTop = 1
    $c2.Shape.TextFrame.MarginBottom = 1

    $c3 = $sTable.Cell(3, $col)
    $c3.Shape.Fill.Solid()
    $c3.Shape.Fill.ForeColor.RGB = $COLOR_WHITE
    $c3.Shape.TextFrame.TextRange.Text = $signDates[$col - 1]
    $c3.Shape.TextFrame.TextRange.Font.Name = "Segoe UI"
    $c3.Shape.TextFrame.TextRange.Font.Size = 7.5
    $c3.Shape.TextFrame.TextRange.Font.Color.RGB = $COLOR_SLATE_MUTED
    $c3.Shape.TextFrame.MarginLeft = 4
    $c3.Shape.TextFrame.MarginRight = 4
    $c3.Shape.TextFrame.MarginTop = 1
    $c3.Shape.TextFrame.MarginBottom = 1
}

# ==============================================================================
# SAVE & CLOSE
# ==============================================================================
$outputPptx = "d:\cherry_spc_project\CHERRY_SPC\CHERRY_SPC_CLOUD_PRESENTATION.pptx"
if (Test-Path $outputPptx) {
    Remove-Item $outputPptx -Force
}

Write-Host "Saving presentation to $outputPptx..."
$pres.SaveAs($outputPptx)
$pres.Close()
$ppt.Quit()
[System.Runtime.InteropServices.Marshal]::ReleaseComObject($ppt) | Out-Null

Write-Host "SUCCESS: CHERRY_SPC_CLOUD_PRESENTATION.pptx generated successfully! Size: $((Get-Item $outputPptx).Length) bytes"
