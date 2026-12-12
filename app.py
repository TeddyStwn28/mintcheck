#!/usr/bin/env python3
"""MintCheck — paste a Solana mint, get a plain-language pre-swap verdict.

Usage:
  python3 app.py check <MINT>            live check (CoinGecko + Solana RPC)
  python3 app.py check <MINT> --mock     offline fixture demo (labelled)
  python3 app.py demo                    three mock examples: ok/risky/rug
  python3 app.py html <MINT> [--mock]    write docs/check.html
  python3 app.py serve [--port 8000]     consumer web UI (stdlib http)
"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).parent))
from src.coingecko import CoinGecko, CoinGeckoError
from src.report import render_html, render_text
from src.solana import check_mint, looks_like_mint
from src.verdict import judge


def run_check(mint, mock=False):
    if not looks_like_mint(mint):
        raise SystemExit(
            "That does not look like a Solana mint address "
            "(base58, 32-44 chars). Paste the token's mint, not a "
            "wallet or a transaction signature.")
    cg = CoinGecko(mock=mock)
    try:
        coin = cg.coin_by_mint(mint)
    except CoinGeckoError as exc:
        coin = None
        cg.calls.append(f"coin lookup failed: {exc}")
    try:
        pools = cg.token_pools(mint)
    except CoinGeckoError as exc:
        pools = []
        cg.calls.append(f"pool lookup failed (degraded): {exc}")
    onchain = check_mint(mint, mock=mock)
    verdict = judge(coin, pools, onchain)
    return coin, pools, onchain, verdict, cg.calls


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MintCheck — before you swap</title><style>
body{font-family:system-ui,sans-serif;background:#0b1020;color:#e8ecf8;
margin:0;padding:32px 18px}.card{max-width:680px;margin:auto}
input{width:100%;padding:14px;border-radius:12px;border:1px solid #334;
background:#151c36;color:#fff;font-size:15px;box-sizing:border-box}
button{margin-top:12px;padding:13px 22px;border:0;border-radius:12px;
background:#2ecc71;font-weight:800;font-size:16px;cursor:pointer}
#out{margin-top:20px;white-space:pre-wrap;background:#151c36;
border-radius:14px;padding:16px;display:none}
small{opacity:.75}</style></head><body><div class="card">
<h1>🛡️ MintCheck</h1>
<p>Someone sent you a Solana token to buy? Paste its <b>mint address</b>
first. We check CoinGecko market/DEX data and the token itself on Solana,
then answer in plain language: can they print more, can they freeze you,
can you get out, who holds it, is everyone selling?</p>
<input id="mint" placeholder="Paste Solana mint address…">
<button onclick="go()">Check before I swap</button>
<div id="out"></div>
<p><small>Risk check only, not financial advice. Data: CoinGecko API +
Solana RPC (read-only, no wallet needed).</small></p></div>
<script>
async function go(){const m=document.getElementById('mint').value.trim();
const out=document.getElementById('out');out.style.display='block';
out.textContent='Checking CoinGecko + Solana…';
const r=await fetch('/api/check?mint='+encodeURIComponent(m));
out.textContent=await r.text();}
</script></body></html>"""


def serve(port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/api/check":
                mint = (parse_qs(parsed.query).get("mint") or [""])[0]
                try:
                    coin, pools, onchain, verdict, calls = run_check(mint)
                    body = render_text(mint, coin, verdict, onchain, calls)
                except SystemExit as exc:
                    body = str(exc)
                data = body.encode()
                self.send_response(200)
                self.send_header("content-type", "text/plain; charset=utf-8")
            else:
                data = PAGE.encode()
                self.send_response(200)
                self.send_header("content-type", "text/html; charset=utf-8")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    print(f"MintCheck UI at http://127.0.0.1:{port}")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "html"):
        p = sub.add_parser(name)
        p.add_argument("mint")
        p.add_argument("--mock", action="store_true")
        p.add_argument("--json", action="store_true")
    sub.add_parser("demo")
    p = sub.add_parser("serve")
    p.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    if args.cmd == "demo":
        from src.fixtures import DEMO_MINTS
        for label, mint in DEMO_MINTS:
            coin, pools, onchain, verdict, calls = run_check(mint, mock=True)
            print(f"\n===== DEMO: {label} =====\n")
            print(render_text(mint, coin, verdict, onchain, calls,
                              mock=True))
        return
    if args.cmd == "serve":
        serve(args.port)
        return
    coin, pools, onchain, verdict, calls = run_check(
        args.mint, mock=args.mock)
    if args.cmd == "html":
        out = Path(__file__).parent / "docs" / "check.html"
        out.parent.mkdir(exist_ok=True)
        out.write_text(render_html(args.mint, coin, verdict,
                                   mock=args.mock))
        print(f"wrote {out}")
    elif args.json:
        print(json.dumps({"mint": args.mint, "mock": args.mock,
                          "coin": (coin or {}).get("name"),
                          "verdict": verdict, "onchain": onchain,
                          "calls": calls}, indent=2, default=str))
    else:
        print(render_text(args.mint, coin, verdict, onchain, calls,
                          mock=args.mock))


if __name__ == "__main__":
    main()
