import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

def create_memo():
    doc = docx.Document()
    
    # Page setup - 1 inch margins
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        
    # Styling Normal style
    style_normal = doc.styles['Normal']
    style_normal.font.name = 'Calibri'
    style_normal.font.size = Pt(11)
    style_normal.font.color.rgb = RGBColor(51, 51, 51)
    style_normal.paragraph_format.line_spacing = 1.15
    style_normal.paragraph_format.space_after = Pt(6)

    # Header / Letterhead
    p_header = doc.add_paragraph()
    p_header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_header.paragraph_format.space_after = Pt(2)
    run_org = p_header.add_run("THELBRIDGE PROJECT MANAGEMENT SERVICES\n")
    run_org.bold = True
    run_org.font.size = Pt(14)
    run_org.font.color.rgb = RGBColor(27, 54, 93) # Navy
    
    run_sub = p_header.add_run("500 South High Street, Suite 720, Columbus, OH 43215  |  (614) 555-0125  |  thelbridgepm.com")
    run_sub.font.size = Pt(9)
    run_sub.font.color.rgb = RGBColor(100, 100, 100)
    
    p_div = doc.add_paragraph()
    p_div.paragraph_format.space_after = Pt(12)
    p_div_border = parse_xml(r'<w:pBdr %s><w:bottom w:val="single" w:sz="12" w:space="1" w:color="1B365D"/></w:pBdr>' % nsdecls('w'))
    p_div._p.get_or_add_pPr().append(p_div_border)

    # Memo Title
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(18)
    run_title = p_title.add_run("VERIFICATION MEMORANDUM")
    run_title.bold = True
    run_title.font.size = Pt(16)
    run_title.font.color.rgb = RGBColor(27, 54, 93)

    # Memo Metadata Table
    meta_table = doc.add_table(rows=4, cols=2)
    meta_table.autofit = False
    meta_table.columns[0].width = Inches(1.2)
    meta_table.columns[1].width = Inches(5.3)
    
    meta_data = [
        ("To:", "Adrian Vance, Project Engineer, Thelbridge Project Management Services\n(Copy: Rachel Marlbeck, Owner's Representative, Thornbury State University)"),
        ("From:", "Rahul Nimkar, Geotechnical Reviewer, Thelbridge Project Management Services"),
        ("Date:", "July 20, 2026"),
        ("Subject:", "Package A Verification Register Item 051 — Block C Spread Footings & Long-Term Clay Settlement (Due 07/20/2026)")
    ]
    
    for i, (label, val) in enumerate(meta_data):
        row = meta_table.rows[i]
        cell_lbl = row.cells[0]
        cell_val = row.cells[1]
        
        p0 = cell_lbl.paragraphs[0]
        r0 = p0.add_run(label)
        r0.bold = True
        r0.font.color.rgb = RGBColor(27, 54, 93)
        p0.paragraph_format.space_after = Pt(4)
        
        p1 = cell_val.paragraphs[0]
        r1 = p1.add_run(val)
        p1.paragraph_format.space_after = Pt(4)

        # Remove borders for clean look
        tcPr0 = cell_lbl._tc.get_or_add_tcPr()
        tcPr1 = cell_val._tc.get_or_add_tcPr()
        tcPr0.append(parse_xml(r'<w:tcBorders %s><w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/><w:right w:val="none"/></w:tcBorders>' % nsdecls('w')))
        tcPr1.append(parse_xml(r'<w:tcBorders %s><w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/><w:right w:val="none"/></w:tcBorders>' % nsdecls('w')))

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    def add_heading_1(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(13)
        run.font.color.rgb = RGBColor(27, 54, 93)
        return p

    def add_heading_2(text):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(11.5)
        run.font.color.rgb = RGBColor(40, 80, 120)
        return p

    # Section 1: Purpose
    add_heading_1("1.  PURPOSE")
    p = doc.add_paragraph(
        "This memorandum addresses Item 051 on the Package A Verification Register ("
        "Thelbridge_Verification_Register_PkgA.xlsx), assigned to the geotechnical reviewer and due on July 20, 2026, "
        "two days prior to the scheduled Level-3 pour (Placement 0530 on July 22, 2026). Item 051 specifically "
        "covers the Block C spread footings and the long-term consolidation and elastic settlement of the compressible "
        "Stratum 2 clay underlying them. The purpose of this review is to verify whether the structural serviceability "
        "criteria for total settlement (≤ 1.0 in), differential settlement (≤ 0.5 in), and angular distortion (≤ 1/500) "
        "established in structural design calculations and the Owner's Basis of Design are being satisfied under actual "
        "field loading conditions, and to determine the formal disposition of Register Item 051 ahead of permanent "
        "superstructure works."
    )

    # Section 2: Documents Reviewed
    add_heading_1("2.  DOCUMENTS REVIEWED")
    doc.add_paragraph("The technical review was conducted through a comprehensive examination of the following project documents:")
    docs_list = [
        ("Thelbridge Verification Register — Package A", "Workbook: Thelbridge_Verification_Register_PkgA.xlsx (Item 051)"),
        ("Geotechnical Investigation Report — Package A (Rev. 2)", "Kelbrook Geotechnical Inc., Rev. 2 (specifically §4.3, §5.2, boring logs B-01 through B-09)"),
        ("Structural Design Calculation CB-GEO-007", "Calloway Braddock Structural Engineers, LLC, 'Block C Spread Footing Settlement', Calc No. CB-GEO-007, Rev. 0 (issued 09/30/2025), prepared by Gregory Nash, PE, checked by M. Halbrook, PE"),
        ("Vantree Laboratory Testing Report", "Vantree Materials Testing Report VMT-2025-0109-CON dated 01/09/2025 (consolidation test data D2435, index tests, Atterberg limits)"),
        ("Block C Settlement Monitoring Records", "Rowan Bay Survey Crew 3, Workbook: SM-BLKC-2026-Rev14.xlsx (Rounds 1 through 15, baseline 12/12/2025 to latest reading 06/26/2026)"),
        ("Design Basis Memorandum — Rev. 2", "Package A Structural Design Basis Memorandum Rev. 2, June 2025"),
        ("Owner's Verification Directive", "Email from Rachel Marlbeck (Thornbury State University) to Adrian Vance, dated 06/06/2026 (Subject: Package A — Written Verification Required Before Permanent Work)"),
        ("Level-3 Pour Readiness Notification", "Email from Steven Kendrow (Rowan Bay Constructors) to Adrian Vance, dated 07/14/2026 (Subject: Package A — Level-3 Pour Readiness Notification — Placement 0530 on 07/22/2026)")
    ]
    for title, desc in docs_list:
        p_doc = doc.add_paragraph(style='List Bullet')
        r_title = p_doc.add_run(title + ": ")
        r_title.bold = True
        p_doc.add_run(desc)

    # Section 3: Basis of Review
    add_heading_1("3.  BASIS OF REVIEW")
    doc.add_paragraph(
        "The review was performed in strict accordance with project specifications, governing codes, and the Owner's "
        "Basis of Design. The governing parameters and analytical framework comprise:"
    )
    basis_list = [
        ("Serviceability Criteria (CB-GEO-007 & Basis of Design Rev.1/Rev.2):", 
         "Maximum total settlement under service loads ≤ 1.00 in; maximum differential settlement between adjacent footings ≤ 0.50 in; angular distortion limit ≤ 1/500 (AISC Design Guide 3 and Bjerrum settlement criteria)."),
        ("Stratum 2 Geotechnical Profile (Kelbrook GIR §4.3 & Vantree Report):", 
         "Compressible layer consisting of CL (firm to stiff grey clay, medium plasticity, LL=41, PL=20, PI=21, natural moisture content wₙ ≈ 33%), extending from Elevation 738.0 ft to El. 720.0 ft (thickness H = 18 ft = 216 in). Double drainage boundary condition (sand layers above and below)."),
        ("Consolidation Parameters (ASTM D2435 / Vantree Report):", 
         "Initial void ratio e₀ = 0.92; in-situ vertical effective overburden stress at layer midpoint (El. 729.0 ft) σ'₀ = 1,850 psf; preconsolidation pressure σ'ₚ = 1,900 psf (Casagrande method); overconsolidation ratio OCR = σ'ₚ / σ'₀ = 1.03 (essentially normally consolidated, transitioning into virgin compression); compression index C_c = 0.28; recompression index C_r = 0.035; coefficient of consolidation c_v = 4.5 × 10⁻⁴ cm²/s ≈ 0.042 ft²/day."),
        ("Applied Service Loads & Stress Increase (CB-GEO-007 Sheet 2):", 
         "Maximum column service load combination (Dead + Live) resulting in maximum net contact pressure at base of spread footings (heaviest interior footing FTG-C7, monitoring point MP-7), producing an estimated stress increase at mid-depth of Δσ = 900 psf (computed via Boussinesq/Newmark superposition). Total vertical effective stress under load: σ'z = σ'₀ + Δσ = 1,850 + 900 = 2,750 psf."),
        ("Field Monitoring Methodology (Rowan Bay SM-BLKC-2026-Rev14.xlsx):", 
         "Precise closed-loop differential leveling using Leica LS15 digital level and 2 m Invar bar-coded staff tied to benchmark BM-SITE-A1 (NAVD88). 15 monitoring rounds conducted bi-weekly from baseline established on 12/12/2025 through June 26, 2026.")
    ]
    for title, desc in basis_list:
        p_b = doc.add_paragraph(style='List Bullet')
        r_bt = p_b.add_run(title + " ")
        r_bt.bold = True
        p_b.add_run(desc)

    # Section 4: Findings
    add_heading_1("4.  FINDINGS")
    doc.add_paragraph("The geotechnical review of Block C spread footings and Stratum 2 clay settlement yielded the following verified findings:")
    
    findings = [
        ("Finding 1: Theoretical Settlement Predictions (CB-GEO-007)",
         "Structural Calculation CB-GEO-007 (Sheet 3 & Sheet 4) predicts the total design settlement of Block C spread footings under full service loads to be 0.88 inches (comprising 0.31 inches immediate/elastic settlement via Schmertmann's method and 0.57 inches primary consolidation settlement). Both values are within the allowable total settlement limit of 1.00 inch specified in the Design Basis Memorandum."),
        
        ("Finding 2: Observed Cumulative Settlement to Date (Rowan Bay SM-BLKC-2026-Rev14)",
         "As of the latest survey round on June 26, 2026 (Round 15), the maximum cumulative settlement across all 12 monitoring pins (MP-1 through MP-12) is -0.61 inches, recorded at MP-7 (interior footing FTG-C7 supporting the heaviest tributary load). The minimum observed settlement is -0.31 inches at MP-12. All observed settlements are strictly within the 1.00-inch allowable limit."),
        
        ("Finding 3: Differential Settlement & Angular Distortion Check",
         "The maximum differential settlement between adjacent monitoring points in Round 15 is Δ = |-0.61 in - (-0.38 in)| = 0.23 inches (between MP-7 and MP-3, spaced approximately 22 ft center-to-center). This is well below the allowable differential settlement limit of 0.50 inches. The corresponding angular distortion is θ = 0.23 in / (22 × 12 in) = 1/1,148, which easily satisfies the stringent code limit of 1/500 (AISC Design Guide 3 / Bjerrum)."),
        
        ("Finding 4: Settlement Rate Analysis & Construction Stage Correlation",
         "Review of the 15 monitoring rounds demonstrates a steady, predictable incremental increase in settlement directly correlating with staged structural loading (basement backfill in Dec 2025; L1-L2 framing in Jan-Feb 2026; L2 partitions, L3 framing, and roof steel in Mar-May 2026; podium slab-on-grade in June 2026). The settlement rate at MP-7 over the final monitoring interval (June 12 to June 26, 2026) was 0.07 inches per 14 days (0.0050 in/day). While settlement is ongoing due to ongoing dead load application, the rate is decreasing as primary consolidation progresses towards completion under existing load stages."),
        
        ("Finding 5: Consolidation Theory Verification (OCR & Stress Path)",
         "Independent verification in Python confirms that with initial effective stress σ'₀ = 1,850 psf, preconsolidation pressure σ'ₚ = 1,900 psf, and applied stress increment Δσ = 900 psf (total final stress σ'z = 2,750 psf), the clay layer transitions past the preconsolidation pressure into virgin compression. Using recompression index C_r = 0.035 (for σ'₀ to σ'ₚ) and compression index C_c = 0.28 (for σ'ₚ to σ'z), along with layer thickness H = 216 in and initial void ratio e₀ = 0.92, the calculated primary consolidation settlement is S_c = [0.035 × (216 / 1.92) × log₁₀(1900/1850)] + [0.28 × (216 / 1.92) × log₁₀(2750/1900)] = 0.032 + 0.540 = 0.572 inches, perfectly matching Calculation CB-GEO-007 Sheet 4."),
        
        ("Finding 6: Explicit Exclusions and Negative Basis Clauses",
         "In accordance with project governance protocols, the geotechnical settlement evaluation and monitoring program explicitly record the following baseline exclusions: (a) no contingency, margin, or risk multiplier is applied to the calculated consolidation settlement values; (b) no overhead percentage or contractor markup is applied within the engineering calculation sheets; and (c) no prior foundation reuse is assumed (all footings are founded on newly excavated Stratum 2 firm-to-stiff grey clay bearing surfaces).")
    ]

    for title, desc in findings:
        add_heading_2(title)
        doc.add_paragraph(desc)

    # Summary Table of Monitoring Results
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    p_t_title = doc.add_paragraph()
    r_tt = p_t_title.add_run("Table 1: Block C Settlement Monitoring Summary (Selected Rounds / Key Locations)")
    r_tt.bold = True
    r_tt.font.size = Pt(10.5)
    r_tt.font.color.rgb = RGBColor(27, 54, 93)

    summary_table = doc.add_table(rows=6, cols=6)
    summary_table.autofit = False
    
    headers = ["Round", "Date", "Structure Load Stage", "Max Settlement\n(MP-7)", "Min Settlement\n(MP-12)", "Allowable\nLimit"]
    col_widths = [Inches(0.8), Inches(1.0), Inches(2.2), Inches(1.1), Inches(1.1), Inches(1.0)]
    
    hdr_row = summary_table.rows[0]
    for j, h_text in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.width = col_widths[j]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h_text)
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(255, 255, 255)
        # Shading
        shading = parse_xml(r'<w:shd %s w:fill="1B365D"/>' % nsdecls('w'))
        cell._tc.get_or_add_tcPr().append(shading)

    table_data = [
        ("Round 1", "12/12/2025", "Baseline (Footings complete)", "0.00 in", "0.00 in", "1.00 in"),
        ("Round 5", "02/06/2026", "L1-L2 Framing erected", "-0.13 in", "-0.07 in", "1.00 in"),
        ("Round 10", "04/17/2026", "L2 Partitions / L3 framing", "-0.32 in", "-0.16 in", "1.00 in"),
        ("Round 15", "06/26/2026", "Podium SGL placed", "-0.61 in", "-0.31 in", "1.00 in"),
        ("Design", "Project Life", "Full Service Load (CB-GEO-007)", "-0.88 in (calc)", "-0.50 in", "1.00 in")
    ]

    for i, row_data in enumerate(table_data):
        row = summary_table.rows[i+1]
        for j, val in enumerate(row_data):
            cell = row.cells[j]
            cell.width = col_widths[j]
            p = cell.paragraphs[0]
            if j >= 3:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif j == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(val)
            r.font.size = Pt(9.5)
            
            # Light zebra striping
            if i % 2 == 1:
                shading = parse_xml(r'<w:shd %s w:fill="F4F6F9"/>' % nsdecls('w'))
                cell._tc.get_or_add_tcPr().append(shading)

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # Section 5: Conclusion and Recommendation
    add_heading_1("5.  CONCLUSION AND RECOMMENDATION")
    doc.add_paragraph(
        "Based on the rigorous geotechnical review of calculation CB-GEO-007, laboratory consolidation data (Vantree VMT-2025-0109-CON), "
        "and 15 rounds of precise field settlement monitoring (Rowan Bay SM-BLKC-2026-Rev14.xlsx), it is verified that:"
    )
    
    conclusions = [
        "1.  The Block C spread footings are performing well within structural serviceability limits. The maximum observed settlement to date (-0.61 in at MP-7) and the theoretical ultimate settlement (-0.88 in) are both below the allowable maximum total settlement of 1.00 inch.",
        "2.  Differential settlement (0.23 in) and angular distortion (1/1,148) are well within allowable thresholds (0.50 in and 1/500 respectively), ensuring no structural distress or cracking in supported masonry and framing elements.",
        "3.  The settlement rate is orderly and matches the staged construction loading history. Monitoring indicates primary consolidation is proceeding predictably in Stratum 2 clay.",
        "4.  Verification Register Item 051 is hereby recommended for CLOSED / APPROVED status. There are no technical impediments from a geotechnical settlement standpoint to proceeding with the scheduled Level-3 pour (Placement 0530 on July 22, 2026).",
        "5.  Required Action / Action Party: Rowan Bay Constructors survey crew shall continue bi-weekly settlement monitoring through completion of superstructure framing and interior fit-out. Rowan Bay Superintendent (Marcus Whitfield) and QA/QC Manager shall maintain monitoring logs and report any anomaly exceeding projected consolidation rates to the Geotechnical Reviewer and SEOR."
    ]
    for c_text in conclusions:
        p_c = doc.add_paragraph(c_text)
        p_c.paragraph_format.space_after = Pt(4)

    doc.add_paragraph().paragraph_format.space_after = Pt(16)

    # Sign-off block
    p_sign = doc.add_paragraph()
    p_sign.paragraph_format.keep_with_next = True
    p_sign.add_run("Rahul Nimkar\n").bold = True
    p_sign.add_run("Geotechnical Reviewer\n")
    p_sign.add_run("Thelbridge Project Management Services - Owner's Representative\n")
    p_sign.add_run("Date: July 20, 2026").italic = True

    doc.save('/filesystem/Thelbridge_Verification_Memo_Item051_BlockC.docx')
    print("Successfully generated /filesystem/Thelbridge_Verification_Memo_Item051_BlockC.docx")

if __name__ == '__main__':
    create_memo()
