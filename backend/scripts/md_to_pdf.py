"""Render a Markdown file to PDF with a clean academic-report style.

Usage: python -m scripts.md_to_pdf <input.md> <output.pdf>
"""
from __future__ import annotations

import sys
from pathlib import Path

import markdown
from weasyprint import HTML, CSS

CSS_STYLES = """
@page {
    size: Letter;
    margin: 0.75in 0.85in 0.85in 0.85in;
    @bottom-right {
        content: counter(page) " / " counter(pages);
        font-size: 9pt;
        color: #888;
    }
    @bottom-left {
        content: "Echo — Capstone Final Report";
        font-size: 9pt;
        color: #888;
    }
}
body {
    font-family: -apple-system, "Helvetica Neue", "PingFang SC", sans-serif;
    font-size: 10.5pt;
    line-height: 1.5;
    color: #222;
}
h1 { font-size: 22pt; color: #b85c2c; border-bottom: 2px solid #b85c2c;
     padding-bottom: 4px; margin-top: 28px; }
h1:first-of-type { margin-top: 0; }
h2 { font-size: 15pt; color: #333; margin-top: 22px; border-bottom: 1px solid #ddd;
     padding-bottom: 2px; }
h3 { font-size: 12pt; color: #444; margin-top: 16px; }
h4 { font-size: 11pt; color: #555; margin-top: 12px; }
p, li { font-size: 10.5pt; }
code { background: #f4ecdd; padding: 1px 4px; border-radius: 3px;
       font-family: "SF Mono", Menlo, Consolas, monospace; font-size: 9.5pt; }
pre { background: #faf6ef; border: 1px solid #ead9b9; border-left: 3px solid #b85c2c;
      padding: 10px 12px; border-radius: 4px; overflow-x: auto;
      font-size: 9pt; line-height: 1.4; page-break-inside: avoid; }
pre code { background: transparent; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 10px 0;
        font-size: 9.5pt; page-break-inside: avoid; }
th, td { border: 1px solid #d4cab2; padding: 6px 8px; text-align: left;
         vertical-align: top; }
th { background: #f4ecdd; color: #5a3b1c; font-weight: 600; }
tr:nth-child(even) td { background: #faf7f1; }
blockquote { border-left: 3px solid #b85c2c; margin: 10px 0; padding: 4px 12px;
             color: #555; background: #faf7f1; font-style: italic; }
hr { border: none; border-top: 1px solid #ddd; margin: 20px 0; }
a { color: #b85c2c; text-decoration: none; }
ul, ol { margin: 6px 0 10px 22px; }
img { max-width: 100%; }
"""


def main() -> None:
    if len(sys.argv) != 3:
        print("usage: python -m scripts.md_to_pdf <input.md> <output.pdf>")
        sys.exit(1)
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    if not src.exists():
        print(f"input not found: {src}")
        sys.exit(1)

    md_text = src.read_text(encoding="utf-8")
    html_body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "codehilite", "toc"],
        extension_configs={"codehilite": {"noclasses": True, "pygments_style": "tango"}},
    )
    html_full = f"""<!doctype html><html><head><meta charset="utf-8"></head>
<body>{html_body}</body></html>"""
    HTML(string=html_full).write_pdf(str(dst), stylesheets=[CSS(string=CSS_STYLES)])
    size_kb = dst.stat().st_size // 1024
    print(f"[ok] {dst}  ({size_kb} KB)")


if __name__ == "__main__":
    main()
