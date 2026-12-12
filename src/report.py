"""Terminal + standalone HTML rendering of a MintCheck verdict."""
from __future__ import annotations

import html

ICON = {"ok": "✅", "warn": "⚠️", "bad": "⛔", "unknown": "❔"}


def render_text(mint, coin, verdict, onchain, calls, mock=False):
    name = (coin or {}).get("name") or "Unknown token"
    sym = str((coin or {}).get("symbol") or "?").upper()
    lines = []
    if mock:
        lines.append("*** MOCK DATA — invented fixture, not live market ***")
    lines += [f"MintCheck — before you swap",
              f"{name} ({sym})",
              f"mint: {mint}",
              f"VERDICT: {verdict['label']}   safety score "
              f"{verdict['score']}/100",
              ""]
    for c in verdict["checks"]:
        lines.append(f"{ICON[c['status']]} {c['question']}")
        lines.append(f"   {c['plain']}")
        lines.append(f"   [{c['figure']}]")
    lines += ["",
              "Risk check only, not financial advice. Always verify the "
              "mint from official links before swapping.",
              "Data: CoinGecko API + Solana RPC (read-only).",
              "Calls made:"]
    lines += [f"  - {c}" for c in calls]
    return "\n".join(lines)


def render_html(mint, coin, verdict, mock=False):
    name = html.escape((coin or {}).get("name") or "Unknown token")
    sym = html.escape(str((coin or {}).get("symbol") or "?").upper())
    rows = "\n".join(
        f'<div class="check {c["status"]}"><div class="q">'
        f'{ICON[c["status"]]} {html.escape(c["question"])}</div>'
        f'<p>{html.escape(c["plain"])}</p>'
        f'<div class="fig">{html.escape(c["figure"])}</div></div>'
        for c in verdict["checks"])
    mock_banner = ('<div class="mock">MOCK DATA — invented fixture, '
                   'not live market</div>') if mock else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MintCheck — {name}</title><style>
body{{font-family:system-ui,sans-serif;background:#0b1020;color:#e8ecf8;
margin:0;padding:24px}} .card{{max-width:720px;margin:auto}}
.mock{{background:#7a4b00;padding:10px;border-radius:10px;text-align:center}}
.verdict{{font-size:28px;font-weight:800;margin:14px 0 4px}}
.score{{opacity:.85;margin-bottom:18px;word-break:break-all}}
.check{{background:#151c36;border-radius:14px;padding:14px 16px;margin:10px 0;
border-left:6px solid #888}} .check.ok{{border-color:#2ecc71}}
.check.warn{{border-color:#f1c40f}} .check.bad{{border-color:#e74c3c}}
.q{{font-weight:700}} .fig{{opacity:.75;font-size:13px}}
footer{{opacity:.7;font-size:13px;margin-top:18px}}</style></head>
<body><div class="card">{mock_banner}
<h1>🛡️ MintCheck</h1><div>{name} ({sym})</div>
<div class="verdict">{html.escape(verdict['label'])}</div>
<div class="score">Safety score {verdict['score']}/100 · mint
{html.escape(mint)}</div>
{rows}
<footer>Risk check only, not financial advice. Verify the mint from
official links before swapping. Data: CoinGecko API + Solana RPC
(read-only).</footer></div></body></html>"""
