"""Shared print CSS for the publication suite."""

CSS = """
@page {
  size: letter;
  margin: 0.7in 0.75in 0.75in 0.75in;
  @bottom-center {
    content: counter(page);
    font-family: "Liberation Serif", "Times New Roman", serif;
    font-size: 9pt;
    color: #333;
  }
}
html, body {
  font-family: "Liberation Serif", "Times New Roman", serif;
  font-size: 11pt;
  line-height: 1.42;
  color: #1a1a1a;
}
h1 { font-size: 16.5pt; margin: 0 0 0.25em 0; line-height: 1.2; }
h2 { font-size: 12.5pt; margin: 0.95em 0 0.35em 0; page-break-after: avoid; }
h3 { font-size: 11pt; margin: 0.75em 0 0.3em 0; page-break-after: avoid; }
p { margin: 0.35em 0 0.55em 0; orphans: 3; widows: 3; }
a { color: #1b3348; }
.kicker { font-size: 9pt; letter-spacing: 0.08em; text-transform: uppercase; color: #8f3d2c; }
.meta { font-size: 10pt; margin-bottom: 0.6em; }
.note { font-size: 9.5pt; color: #333; }
table { width: 100%; border-collapse: collapse; margin: 0.4em 0 0.8em 0; page-break-inside: avoid; font-size: 9.3pt; }
th, td { border: 0.4pt solid #bbb; padding: 3px 5px; text-align: left; vertical-align: top; }
th { background: #f0ebe1; }
.observed { border-left: 3px solid #2f5d50; padding-left: 0.6em; }
.hypothetical { border-left: 3px solid #b0893e; padding-left: 0.6em; }
ul, ol { margin: 0.3em 0 0.6em 1.2em; }
li { margin: 0.15em 0; }
.small { font-size: 9pt; }
"""

BRIEF_CSS = CSS + """
@page { margin: 0.55in 0.6in 0.55in 0.6in; }
body { font-size: 9.6pt; line-height: 1.28; }
h1 { font-size: 14.5pt; }
h2 { font-size: 11pt; margin: 0.55em 0 0.2em 0; }
p { margin: 0.2em 0 0.35em 0; }
table { font-size: 8.5pt; margin: 0.25em 0 0.45em 0; }
"""
