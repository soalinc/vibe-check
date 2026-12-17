#!/usr/bin/env python3
"""Render a Vibe check markdown report as a single, self-contained, Soal Labs branded HTML file.

Usage: python3 render_report.py vibe-check-report.md vibe-check-report.html

Standard library only. Fonts, logo, and texture are embedded, so the HTML works
offline and can be forwarded as one file or printed to PDF from any browser.
Expects the structure in references/report-template.md.
"""
import base64
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
VERSION_FILE = os.path.join(HERE, "..", "VERSION")
REPO_URL = "github.com/soalinc/vibe-check"

SEV = {"critical": "sev-critical", "high": "sev-high", "medium": "sev-medium", "low": "sev-low"}
VERDICT = {"failed": "verdict-red", "improvements recommended": "verdict-amber", "passed": "verdict-green"}


def b64(path):
    with open(path, "rb") as fh:
        return base64.b64encode(fh.read()).decode("ascii")


def svg(name, cls):
    with open(os.path.join(ASSETS, "brand", name), encoding="utf-8") as fh:
        s = fh.read()
    s = re.sub(r"<\?xml[^>]*>\s*", "", s)
    s = re.sub(r'\swidth="[^"]*"\s+height="[^"]*"', ' class="%s"' % cls, s, count=1)
    return s


def inline(text):
    t = html.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', t)
    return t


def sev_cell(text):
    p = re.fullmatch(r"\s*(\d{1,3})%\s*", text)
    if p:
        v = max(0, min(100, int(p.group(1))))
        return '<span class="pct">%d%%</span>' % v
    m = re.match(r"\s*(Critical|High|Medium|Low)\b(.*)", text)
    if not m:
        return inline(text)
    return '<span class="sev %s"><i></i>%s</span>%s' % (SEV[m.group(1).lower()], m.group(1), inline(m.group(2)))


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def render_table(rows):
    head, body = rows[0], [r for r in rows[2:]]
    if [h.lower() for h in head] == ["critical", "high", "medium", "low"]:
        vals = body[0] if body else ["0"] * 4
        cells = "".join('<div class="count"><span class="sev %s"><i></i>%s</span><b>%s</b></div>' % (SEV[h.lower()], h, html.escape(v)) for h, v in zip(head, vals))
        return '<div class="counts">%s</div>' % cells
    if len(head) == 2 and head[0].lower() == "scope":
        shown_in_band = ("repository", "version reviewed", "date")
        rows_html = "".join("<tr><th>%s</th><td>%s</td></tr>" % (inline(r[0]), inline(r[1])) for r in body if len(r) >= 2 and r[0].lower() not in shown_in_band)
        return '<div class="box"><table class="scope">%s</table></div>' % rows_html if rows_html else ""
    numeric = {i for i, h in enumerate(head) if h.lower() in ("score",)}
    th = "".join('<th%s>%s</th>' % (' class="num"' if i in numeric else "", inline(h)) for i, h in enumerate(head))
    trs = []
    group_col = head[0].lower() == "group"
    prev = None
    for r in body:
        if group_col and r:
            shown = r[0] if r[0] != prev else ""
            prev = r[0]
            r = [shown] + r[1:]
        tds = []
        for i, c in enumerate(r):
            cls = ' class="num"' if i in numeric else (' class="id"' if head[i].lower() == "id" else "")
            tds.append("<td%s>%s</td>" % (cls, sev_cell(c)))
        trs.append("<tr>%s</tr>" % "".join(tds))
    return '<div class="box"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (th, "".join(trs))


def render(md):
    lines = md.splitlines()
    title, verdict, verdict_text, meta = "Vibe check", None, "", {}
    readiness = None
    out, i, in_finding = [], 0, False
    para, items = [], []

    def flush():
        nonlocal para, items
        if para:
            out.append("<p>%s</p>" % inline(" ".join(para)))
            para = []
        if items:
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % inline(x) for x in items))
            items = []

    def close_finding():
        nonlocal in_finding
        if in_finding:
            flush()
            out.append("</div></section>")
            in_finding = False

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith("# "):
            flush(); title = s[2:].strip()
        elif s.startswith("## "):
            close_finding(); flush()
            heading = s[3:].strip()
            if heading.lower() != "executive summary":   # the rating block opens the summary
                cls = ' class="newpage"' if heading.lower() in ("findings", "action plan") else ""
                out.append('<h2%s>%s</h2>' % (cls, inline(heading)))
        elif s.startswith("### "):
            close_finding(); flush()
            parts = [p.strip() for p in s[4:].split("·")]
            fid, sev, ftitle = (parts + ["", "", ""])[:3] if len(parts) >= 3 else ("", "", s[4:])
            sev_html = sev_cell(sev) if sev else ""
            out.append('<section class="finding"><div class="finding-head"><span class="fid">%s</span>%s<h3>%s</h3></div><div class="finding-body">' % (html.escape(fid), sev_html, inline(ftitle)))
            in_finding = True
        elif s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i])); i += 1
            if len(rows) >= 2 and rows[0][0].lower() == "scope":
                for r in rows[2:]:
                    if len(r) >= 2:
                        meta[r[0].lower()] = r[1]
            if in_finding and not rows[0][0].lower().startswith("id"):
                pass
            elif in_finding:
                close_finding()
            out.append(render_table(rows))
            continue
        elif re.match(r"^[-*] ", s):
            if para:
                flush()
            items.append(s[2:])
        elif not s:
            flush()
        else:
            rm = re.match(r"^\*\*Readiness score:\s*(\d{1,3})\s*/\s*100\.?\*\*", s, re.I)
            if rm:
                readiness = int(rm.group(1)); i += 1; continue
            m = re.match(r"^\*\*(?:Result|Verdict):\s*(Passed|Improvements recommended|Failed)\.?\*\*\s*(.*)", s, re.I)
            if m and verdict is None:
                verdict, verdict_text = m.group(1), m.group(2)
                while i + 1 < len(lines) and lines[i + 1].strip() and not lines[i + 1].strip().startswith(("|", "#", "-", "**")):
                    i += 1; verdict_text += " " + lines[i].strip()
            elif in_finding and re.match(r"^\*\*[^*]+[.:]\*\*", s):
                flush()
                lm = re.match(r"^\*\*([^*]+?)[.:]?\*\*:?\s*(.*)", s)
                if lm.group(1).lower().startswith("ask your ai") and out and out[-1].startswith('<div class="frow">'):
                    out[-1] = out[-1][:-len("</div></div>")] + '<div class="prompt"><span>Ask your AI</span>%s</div></div></div>' % inline(lm.group(2))
                else:
                    out.append('<div class="frow"><div class="flabel">%s</div><div class="fval">%s</div></div>' % (inline(lm.group(1)), inline(lm.group(2))))
            elif re.match(r"^\*\*[^*]+\*\*$", s):
                flush(); out.append('<h4>%s</h4>' % inline(s.strip("*")))
            else:
                if items:
                    flush()
                para.append(s)
        i += 1
    close_finding(); flush()
    return title, verdict, verdict_text, meta, readiness, "\n".join(out)


CSS = r"""
@font-face{font-family:"Geist";font-weight:400;src:url(data:font/woff2;base64,%(g400)s) format("woff2")}
@font-face{font-family:"Geist";font-weight:500;src:url(data:font/woff2;base64,%(g500)s) format("woff2")}
@font-face{font-family:"Geist";font-weight:600;src:url(data:font/woff2;base64,%(g600)s) format("woff2")}
@font-face{font-family:"Geist Mono";font-weight:400;src:url(data:font/woff2;base64,%(gm)s) format("woff2")}
:root{--ink:#16211B;--t2:#3E4A44;--t3:#5B6661;--page:#FEFDFA;--box:#FFFFFF;--wash:#F6F6F4;--line:#E2E2DE;--strong:#D6D7D2;
--main:#2F4845;--tint:#E7F1E9;--cream:#F3F0E8;--om2:#C7CEC4;--omb:#E4E6DE;--deep:#0D2019;--ok:#05976A;--warn:#F19A37;--alert:#EB4E3D;
--sans:"Geist","Helvetica Neue",Arial,sans-serif;--mono:"Geist Mono",ui-monospace,Menlo,Consolas,monospace}
*{box-sizing:border-box}
html{background:var(--page)}
body{margin:0;background:var(--page);color:var(--ink);font:400 15px/1.6 var(--sans);-webkit-font-smoothing:antialiased}
.deep{background-color:var(--deep);background-image:url(data:image/jpeg;base64,%(grain)s);background-size:440px auto;background-blend-mode:soft-light;position:relative;overflow:hidden}
.deep::after{content:"";position:absolute;inset:0;background:var(--deep);opacity:.65;pointer-events:none}
.deep>*{position:relative;z-index:1}
.band{padding:26px 64px 32px;color:var(--cream)}
.band-top{display:flex;justify-content:space-between;align-items:center;margin-bottom:48px}
.logo{height:24px;width:auto;display:block}
.band-meta{font:400 10.5px/1.4 var(--mono);color:var(--om2);text-align:right}
.band-meta b{color:#fff;font-weight:400}
.band h1{font:600 46px/1.06 var(--sans);letter-spacing:-.035em;margin:0 0 14px;max-width:640px;color:var(--cream);text-wrap:balance}
.rating{margin:0 0 20px;display:grid;grid-template-columns:1fr 190px;gap:32px;align-items:start}
.readiness{background:var(--box);border:1px solid var(--strong);padding:14px 16px}
.r-label{font:400 13px/1.3 var(--sans);color:var(--t3)}
.r-value{font:600 36px/1.1 var(--sans);letter-spacing:-.035em;margin:4px 0 10px}
.r-value span{font:400 15px/1 var(--mono);color:var(--t3);letter-spacing:0;margin-left:4px}
.bar{display:block;height:6px;background:var(--mist,#D8E5DB);position:relative;overflow:hidden}
.bar i{position:absolute;left:0;top:0;bottom:0;background:var(--main)}
.pct{font:400 12.5px/1.45 var(--mono)}
.verdict{display:flex;align-items:center;gap:10px;font:600 21px/1.3 var(--sans);letter-spacing:-.02em;color:var(--ink);margin-bottom:8px}
.verdict i{width:9px;height:9px;border-radius:50%%;display:inline-block}
.verdict-red i{background:var(--alert)}.verdict-amber i{background:var(--warn)}.verdict-green i{background:var(--ok)}
.rating .lede{font:400 17px/1.6 var(--sans);color:var(--t2);max-width:680px;margin:0;text-wrap:pretty}
.band h1{margin-bottom:0}
main{max-width:816px;margin:0 auto;padding:40px 64px 24px}
h2{font:600 21px/1.3 var(--sans);letter-spacing:-.02em;margin:48px 0 16px}
h3{font:600 17px/1.35 var(--sans);margin:0}
h4{font:500 13px/1.4 var(--sans);color:var(--t3);margin:20px 0 8px;padding-bottom:6px;border-bottom:1px solid var(--strong)}
p{margin:0 0 12px;text-wrap:pretty}
ul{list-style:none;padding:0;margin:0 0 12px}
li{position:relative;padding-left:18px;margin-bottom:6px;text-wrap:pretty}
li::before{content:"";position:absolute;left:0;top:.62em;width:6px;height:6px;background:var(--main)}
code{font:400 12.5px/1.4 var(--mono);background:var(--wash);padding:1px 4px}
strong{font-weight:600}
a{color:var(--main)}
.box{background:var(--box);border:1px solid var(--strong);margin:0 0 16px}
table{width:100%%;border-collapse:collapse;font-size:13.5px;line-height:1.45}
thead th{background:var(--deep);color:#fff;font:500 13px/1.3 var(--sans);text-align:left;padding:13px 12px;vertical-align:middle}
.id{white-space:nowrap;font-family:var(--mono);font-size:12px;color:var(--main)}
td{padding:10px 12px;border-top:1px solid var(--line);vertical-align:top;text-wrap:pretty}
tbody tr:first-child td{border-top:0}
.num{text-align:right;font-family:var(--mono);white-space:nowrap}
thead th.num{font-family:var(--sans)}
table.scope th{width:150px;text-align:left;font:500 13px/1.45 var(--sans);color:var(--t3);padding:9px 12px;border-top:1px solid var(--line);vertical-align:top;background:none}
table.scope td{padding:9px 12px}
table.scope tr:first-child th{border-top:0}
.sev{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;font-weight:500}
.sev i{width:7px;height:7px;border-radius:50%%;display:inline-block;flex:none}
.sev-critical i{background:var(--alert)}.sev-high i{background:var(--warn)}.sev-medium i{background:var(--t3)}.sev-low i{background:var(--strong)}
.counts{display:grid;grid-template-columns:repeat(4,1fr);background:var(--box);border:1px solid var(--strong);margin:4px 0 20px}
.count{padding:14px 18px;border-right:1px solid var(--line)}.count:last-child{border-right:0}
.count .sev{font:400 13px/1 var(--sans);color:var(--t3)}
.count b{display:block;font:600 28px/1.1 var(--sans);letter-spacing:-.03em;margin-top:8px}
.finding{background:var(--box);border:1px solid var(--strong);margin:0 0 16px;break-inside:avoid}
.finding-head{display:flex;align-items:baseline;gap:12px;padding:14px 20px;border-bottom:1px solid var(--line)}
.fid{font:400 12px/1 var(--mono);color:var(--main)}
.finding-head .sev{font-size:13px}
.finding-body{padding:6px 20px 10px}
.frow{display:grid;grid-template-columns:150px 1fr;gap:16px;padding:8px 0;border-top:1px solid var(--line);font-size:14px}
.frow:first-child{border-top:0}
.prompt{margin-top:6px;padding:8px 10px;background:var(--wash);font-size:13px;color:var(--t2)}
.prompt span{display:block;font:500 11px/1.4 var(--sans);color:var(--main);margin-bottom:2px}
.flabel{color:var(--t3);font-weight:500;font-size:13px;padding-top:1px}
.disclaimer{margin:40px 0 0;padding:20px 0 24px;break-inside:avoid;border-top:1px solid var(--strong);display:grid;grid-template-columns:auto 1fr;gap:18px;align-items:start}
.mark{height:30px;width:auto}
.disclaimer p{font:400 12px/1.55 var(--sans);color:var(--t3);margin:0 0 6px}
.disclaimer .foot{font:400 10.5px/1.4 var(--mono);color:var(--t3)}
@media print{@page{size:letter;margin:12mm 0 12mm}@page:first{margin-top:0}
.deep{background-image:none}.deep::after{display:none}
h2.newpage{break-before:page;margin-top:0}
h2+h4{margin-top:4px}
body{font-size:9pt;line-height:1.4}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}
.band{padding:18px 44px 20px}.band-top{margin-bottom:22px}.band h1{font-size:30px;margin-bottom:0}.rating .lede{font-size:11pt}.verdict{font-size:15pt}.rating{margin-bottom:14px;grid-template-columns:1fr 160px;gap:20px}.r-value{font-size:26px;margin-bottom:6px}.readiness{padding:10px 12px}
main{padding:18px 44px 0;max-width:none}h2{font-size:14pt;margin:18px 0 8px;break-after:avoid}h4{margin:12px 0 6px}
table{font-size:8.5pt}thead th{padding:7px 10px;font-size:8.5pt}td{padding:5px 10px}table.scope th,table.scope td{padding:5px 10px}
.counts{margin-bottom:12px}.count{padding:8px 14px}.count b{font-size:20px;margin-top:4px}
.finding{break-inside:avoid;page-break-inside:avoid;margin-bottom:8px}.finding-head{padding:8px 14px;break-after:avoid}.finding-head h3{font-size:11pt}
.finding-body{padding:0 12px 2px}.frow{grid-template-columns:96px 1fr;gap:10px;padding:2px 0;font-size:8.5pt;break-inside:avoid}.flabel{font-size:8.5pt}.prompt{font-size:8pt;padding:4px 8px;margin-top:3px}.finding-head{padding:6px 12px}
li{margin-bottom:3px}p{margin-bottom:8px}.box{margin-bottom:10px;break-inside:auto}tr{break-inside:avoid}
.disclaimer{margin-top:20px;padding-top:12px}.disclaimer p{font-size:8pt}}
@media (max-width:700px){.rating{grid-template-columns:1fr}.band,main,.disclaimer{padding-left:24px;padding-right:24px}.band h1{font-size:34px}.frow{grid-template-columns:1fr;gap:2px}.counts{grid-template-columns:repeat(2,1fr)}}
"""


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: render_report.py report.md report.html")
    with open(sys.argv[1], encoding="utf-8") as fh:
        md = fh.read()
    title, verdict, vtext, meta, readiness, body = render(md)
    version = open(VERSION_FILE).read().strip() if os.path.exists(VERSION_FILE) else ""
    fonts = os.path.join(ASSETS, "fonts")
    css = CSS % {"g400": b64(os.path.join(fonts, "Geist-Regular.woff2")), "g500": b64(os.path.join(fonts, "Geist-Medium.woff2")),
                 "g600": b64(os.path.join(fonts, "Geist-SemiBold.woff2")), "gm": b64(os.path.join(fonts, "GeistMono-Regular.woff2")),
                 "grain": b64(os.path.join(ASSETS, "brand", "grain.jpg"))}
    meta_bits = []
    if meta.get("repository"):
        meta_bits.append(html.escape(re.sub(r"`", "", meta["repository"])))
    if meta.get("version reviewed"):
        meta_bits.append(html.escape(re.sub(r"`", "", meta["version reviewed"])))
    if meta.get("date"):
        meta_bits.append(html.escape(meta["date"]))
    band_meta = " / ".join(meta_bits) + ("<br><b>Automated review</b>" if meta_bits else "<b>Automated review</b>")
    score_html = ""
    if readiness is not None:
        score_html = ('<div class="readiness"><div class="r-label">Readiness score</div><div class="r-value">%d<span>/100</span></div>'
                      '<div class="bar"><i style="width:%d%%"></i></div></div>') % (readiness, max(0, min(100, readiness)))
    vclass = VERDICT.get((verdict or "").lower(), "")
    verdict_html = '<div class="verdict %s"><i></i>Result: %s</div>' % (vclass, html.escape(verdict[:1].upper() + verdict[1:].lower())) if verdict else ""
    disclaimer = (
        '<footer class="disclaimer">%s<div>'
        "<p><strong>About this report.</strong> Generated by Vibe check, an open-source Claude skill from Soal Labs. "
        "It was produced automatically by AI from a static review of the code and its configuration. It isn't a penetration test, "
        "and it isn't an assessment, audit, or certification by Soal Labs. Findings may be incomplete or wrong; confirm them before acting. "
        "The report is provided as is, without warranty of any kind.</p>"
        '<p class="foot">Vibe check %s%s / soallabs.com</p></div></footer>'
    ) % (svg("mark-primary.svg", "mark"), html.escape(version), (" / " + REPO_URL) if REPO_URL else "")
    doc = (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>%s</title><style>%s</style></head><body>"
        '<header class="band deep"><div class="band-top">%s<div class="band-meta">%s</div></div>'
        "<h1>%s</h1></header>"
        '<main><section class="rating"><div class="rating-text">%s<p class="lede">%s</p></div>%s</section>%s%s</main></body></html>'
    ) % (html.escape(title), css, svg("logo-white.svg", "logo"), band_meta, inline(title), verdict_html, inline(vtext), score_html, body, disclaimer)
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        fh.write(doc)
    print("wrote %s (%d KB)" % (sys.argv[2], len(doc) // 1024))


if __name__ == "__main__":
    main()
