# 🛡️ MintCheck — before you swap

A consumer pre-swap safety check for Solana tokens, built on the
**CoinGecko API** for the Superteam × CoinGecko *Long Tail* hackathon
(Consumer Apps track).

Someone in a chat sends you a mint address and says "ape in, it's about
to send". MintCheck is the 10 seconds before you swap: paste the mint,
get a plain-language verdict — 🟢 Looks OK / 🟡 Caution / 🟠 High risk /
🔴 Avoid — answering the six questions a non-expert actually asks:

1. **Is this a known token?** (CoinGecko listing, rank, market cap)
2. **Can the team print more or freeze me?** (mint/freeze authority)
3. **Can I get out?** (DEX liquidity + estimated exit slippage for a
   $100 / $1,000 sell)
4. **Who holds it?** (top-1 / top-10 wallet concentration)
5. **Are people rushing for the exit?** (24h buy vs sell transactions)
6. **How new is this?** (oldest DEX pool age, thin-market check)

Every answer shows the raw figure behind it. Anything that cannot be
verified is marked ❔ and *lowers* the score — unknown never counts as
safe. No wallet, no signing, no funds move. Risk check only, not
financial advice.

## Run it (60 seconds, no key needed)

```bash
python3 app.py demo                    # 3 labelled MOCK examples: ok / risky / rug-shaped
python3 app.py serve                   # consumer web UI at http://127.0.0.1:8000
python3 -m unittest discover -s tests  # 12 tests
```

## Run it live

Claim the free hackathon Analyst key (form linked on the Superteam Earn
listing, closes 12 Dec 23:59 UTC), then:

```bash
export COINGECKO_API_KEY=<your key>    # never commit this
export COINGECKO_PLAN=analyst
python3 app.py check DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263   # BONK
python3 app.py html <MINT>             # writes docs/check.html verdict card
python3 app.py serve                   # web UI, live checks
```

Python 3.10+, standard library only — nothing to install. See
`.env.example`. Honest note: without a key the public CoinGecko host
answers identity/market data but the onchain pool endpoint returns 401,
and the public Solana RPC rate-limits holder lookups (429) — MintCheck
degrades to ❔ unknown checks instead of guessing. With the Analyst key
(and optionally your own `SOLANA_RPC_URL`) all six checks populate.

## How CoinGecko API is used

CoinGecko data is the product, not decoration:

| Endpoint | What MintCheck does with it |
|---|---|
| `GET /coins/solana/contract/{mint}` | Resolves a pasted mint to a known token: name, symbol, market-cap rank, market cap, 24h volume and price change. No listing = first red flag |
| `GET /onchain/networks/solana/tokens/{mint}/pools` (GeckoTerminal data) | DEX reality check: total pool reserve (liquidity you can actually exit into), 24h buy vs sell transaction counts (sell pressure), oldest pool age |

Liquidity reserve feeds an explicit exit-slippage estimate (simple
constant-product approximation, labelled an estimate) so "thin
liquidity" becomes "a $1,000 sell moves price ~5%" instead of jargon.
Every verdict ends with the exact API calls made (provenance), and data
is attributed to CoinGecko wherever shown.

## How Solana is used

- The input is a **Solana mint address**; the market checked is Solana
  DEX pools (`networks/solana/...`).
- MintCheck asks Solana itself via read-only JSON-RPC
  (`SOLANA_RPC_URL`, public mainnet-beta by default):
  `getAccountInfo` on the mint → does it exist, decimals, supply, and
  the classic rug flags — **mint authority** (supply can inflate) and
  **freeze authority** (you can be blocked from selling);
  `getTokenLargestAccounts` → top-1/top-10 holder concentration.
- Read-only: no wallet connection, no signing, no transactions.

## Verdict policy (documented, tunable in `src/verdict.py`)

Safety score 0–100, penalties per failed check: unlisted on CoinGecko
−25, mint+freeze authority live −35, thin liquidity (<$50k reserve)
−18, top-10 holders ≥70% −22, sells ≥2× buys −14, pool <7 days old
−5, and every unverifiable check also costs points. ≥80 Looks OK,
55–79 Caution, 35–54 High risk, <35 Avoid. A nonexistent mint is
called out directly. The score is a triage aid, not a guarantee: a
renounced, liquid token can still go to zero.

## Architecture

```
app.py              CLI (check|demo|html) + consumer web UI (serve)
src/coingecko.py    CoinGecko REST client (live + mock), provenance log
src/solana.py       Solana RPC: authority + holder concentration
src/verdict.py      six-question plain-language verdict engine
src/report.py       terminal verdict + standalone HTML verdict card
src/fixtures.py     deterministic MOCK data (labelled, demo/tests)
tests/              12 unit tests (validation, math, verdict ordering)
docs/               sample mock demo, sample live check, verdict card
```

## Screenshots

![Live BONK verdict card](docs/screenshot-check-bonk.png)
![Live BONK terminal check](docs/screenshot-check-terminal.png)
![Live WSOL terminal check](docs/screenshot-check-wsol.png)
![Mock demo](docs/screenshot-demo-mock.png)

- `docs/check.html` — generated verdict card (open in a browser).
- `docs/sample-live-bonk-analyst.txt` — live Analyst-key check of BONK,
  13 Dec 2026 00:24 WIB via `pro-api.coingecko.com`: **94/100 Looks OK**.
  The pool endpoint now returns data (reserve $654,346, 5,622 buys vs
  6,826 sells, pool age 1,437d); holder concentration still honestly
  ❔ from the public Solana RPC limit, and that lowers the score.
- `docs/sample-live-wsol-analyst.txt` — live Analyst-key WSOL check,
  90/100, same honest holder ❔.
- `docs/sample-mock-demo.txt` — offline demo: healthy 100/100,
  risky 39/100, rug-shaped 0/100 (invented fixture data, labelled MOCK).
- `docs/sample-live-bonk.txt` — earlier keyless live BONK check,
  12 Dec 2026: pool/holder checks ❔ (401/429) instead of fabricated.

## Built during the hackathon

Built from scratch during the Long Tail build window (from 1 Dec 2026)
for the Consumer Apps track. A different product from any screening/
agent tool: one mint in, one plain-language verdict out, for the person
about to swap.

## Honest limitations

- Exit slippage is a constant-product approximation from total reserve,
  not a routed quote; concentrated-liquidity pools differ.
- Holder concentration counts token accounts, not people; exchange/pool
  wallets inflate top-10 for big tokens, and one person can split wallets.
- CoinGecko listing is a legitimacy signal, not proof; always verify
  the mint from the project's official links.
