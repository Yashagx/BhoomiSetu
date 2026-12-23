"""Publish the two local A4 editions, verify text, and render every page for inspection."""

import base64
import re
from pathlib import Path

import markdown
import pypdfium2 as pdfium
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

STYLE = """
@page {size:A4;margin:0}
*{box-sizing:border-box}
body{margin:0;color:#28455b;font:11.2pt/1.43 'Segoe UI',sans-serif}
section{position:relative;width:210mm;height:296.7mm;padding:13mm 15mm 15mm;break-after:page;border-top:2.7mm solid #102e47}
section:last-child{break-after:auto}
header,footer{display:flex;align-items:center;justify-content:space-between;color:#587285;font-size:9pt}
header{padding-bottom:4mm;border-bottom:1px solid #bfd6da;font-weight:600}
header strong{color:#0c3653;font-size:15pt;letter-spacing:-.4pt}
header strong:before{content:"";display:inline-block;background:#087d71;width:12px;height:12px;border-radius:3px;margin-right:7px}
footer{position:absolute;bottom:10mm;left:15mm;right:15mm;border-top:1px solid #ccdce0;padding-top:3mm}
main{padding-top:7mm}
h1,h2,h3,strong{color:#102e47}
h1,h2{font-size:24pt;line-height:1.13;margin:0 0 5mm;letter-spacing:-.6pt}
h1{font-size:30pt}
h3{font-size:14pt;color:#006d64;margin:4mm 0 1.4mm}
p{margin:0 0 2.8mm}
ul,ol{margin:2mm 0 4mm;padding-left:6mm}
li{margin:1.3mm 0}
code{font:9.6pt Consolas,monospace;color:#00695f;overflow-wrap:anywhere}
pre{padding:3mm;background:#f0f6f8;white-space:pre-wrap}
img{display:block;border:1px solid #cedee3;width:100%;margin:4mm auto 1.5mm;border-radius:2mm}
img+em{display:block;text-align:center;color:#526e81;font-size:9.5pt}
blockquote{padding:4mm 5mm;background:#e9f6f3;border-left:1.2mm solid #098076;margin:5mm 0 0}
blockquote p{margin:0}
table{font-size:10.4pt;border-collapse:collapse;width:100%;margin:4mm 0}
td,th{text-align:left;vertical-align:top;padding:2.4mm;border-bottom:1px solid #d4e2e5}
th{background:#103550;color:white}
tr:nth-child(even){background:#f2f7f8}
.flow{display:flex;align-items:center;gap:9px;margin:6mm 0;color:#10766a;font-weight:600}
.flow b{background:#113954;flex:1;text-align:center;padding:4mm 2mm;font-size:10.5pt;border-radius:2mm;color:white}
.flow b:last-child{background:#097367}
"""
OUT = Path("tmp/phase2a-proof")
OUT.mkdir(parents=True, exist_ok=True)


def publish(browser, source, edition):
    path = Path(source)
    pages = path.read_text("utf8").strip().split("\n---\n")
    html = "<meta charset=utf-8><style>" + STYLE + "</style>"
    for number, content in enumerate(pages, 1):
        body = markdown.markdown(content, extensions=["tables", "fenced_code"])

        def inline(match, root=path.parent):
            data = (root / match[1]).read_bytes()
            return 'src="data:image/png;base64,' + base64.b64encode(data).decode() + '"'

        body = re.sub(r'src="([^"]+\.png)"', inline, body)
        html += f"""<section><header><strong>BhoomiSetu AI</strong>PHASE 2A &nbsp; / &nbsp; {edition}</header><main>{body}</main>
        <footer><span>Yash Agarwal &nbsp; · &nbsp; SRM Institute of Science and Technology</span><span>23 DEC 2026 &nbsp; / &nbsp; {number:02d} of {len(pages):02d}</span></footer></section>"""
    page = browser.new_page()
    page.set_content(html)
    page.evaluate("document.fonts.ready")
    overflow = page.evaluate(
        """Array.from(document.querySelectorAll('section'),s=>Math.round(s.querySelector('main').getBoundingClientRect().bottom-s.querySelector('footer').getBoundingClientRect().top))"""
    )
    print(edition, "clearance check", overflow)
    assert max(overflow) < -4
    pdf = path.with_suffix(".pdf")
    page.pdf(path=pdf, print_background=True, prefer_css_page_size=True)
    reader = PdfReader(pdf)
    assert len(reader.pages) == len(pages)
    for sheet in reader.pages:
        text = sheet.extract_text()
        assert "BhoomiSetu" in text and len(text) > 180
    with pdfium.PdfDocument(pdf) as doc:
        proofs = []
        for i, sheet in enumerate(doc):
            buf = sheet.render(scale=1.25)
            buf.to_pil().save(OUT / f"{edition}_{i + 1}.png")
            import io

            small = io.BytesIO()
            sheet.render(scale=0.48).to_pil().save(small, format="PNG")
            proofs.append(
                '<img src="data:image/png;base64,' + base64.b64encode(small.getvalue()).decode() + '">'
            )
    page.set_viewport_size({"width": 1200, "height": 300})
    page.set_content(
        '<body style="background:#bbc8cc;display:grid;grid-template-columns:repeat(4,1fr);gap:8px">'
        + "".join(proofs)
    )
    page.screenshot(path=OUT / (edition + ".png"), full_page=True)
    page.close()
    print(pdf, len(pages), pdf.stat().st_size)


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(channel="chrome") as browser:
        publish(browser, "docs/handbooks/PHASE_2A_HANDBOOK.md", "HANDBOOK")
        publish(browser, "docs/review/PHASE_2A_INVESTIGATION_RESEARCH_EVIDENCE.md", "RESEARCH EVIDENCE")
