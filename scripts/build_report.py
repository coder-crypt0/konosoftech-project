"""Build a local, printable report from the same Markdown study used in Git."""
from pathlib import Path
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
body = MarkdownIt("commonmark").enable("table").render((ROOT / "docs" / "STUDY.md").read_text(encoding="utf-8"))
body = body.replace('<pre><code class="language-mermaid">', '<pre class="mermaid">').replace('</code></pre>', '</pre>')
html = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Speech Graph · Technical study</title><style>
body{font:16px/1.75 Arial,sans-serif;color:#263448;max-width:980px;margin:40px auto;padding:0 28px;background:#fff}h1{font-size:30px;line-height:1.3}h2{font-size:21px;margin-top:34px;border-top:1px solid #dfe5ec;padding-top:20px}h3{font-size:17px}a{color:#224978}table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.6}th,td{border:1px solid #d6dde6;text-align:left;padding:10px;vertical-align:top}th{background:#f1f4f8}pre{overflow:auto;padding:20px;background:#f7f9fb;font-size:13px}.mermaid{background:white;text-align:center}code{background:#f2f4f7;padding:2px 4px}button{padding:9px 14px;background:white;border:1px solid #bdc8d5;cursor:pointer;color:#224978;font-size:14px}.top{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #dfe5ec;padding-bottom:15px;margin-bottom:25px}@media print{body{max-width:none;margin:0;font-size:11pt}.top{display:none}h2{break-after:avoid}table{font-size:9pt}tr{break-inside:avoid}.mermaid svg{max-height:380px}}
</style></head><body><div class="top"><a href="/">Back to workbench</a><button onclick="window.print()">Print / save PDF</button></div>'''+body+'''<script src="/static/vendor/mermaid.min.js"></script><script>mermaid.initialize({startOnLoad:true,theme:'neutral',securityLevel:'strict'});</script></body></html>'''
(ROOT / "static" / "report.html").write_text(html, encoding="utf-8")
print("Built static/report.html")
