"""Solana read-only checks: mint/freeze authority + holder concentration.

JSON-RPC only: getAccountInfo (mint), getTokenLargestAccounts,
getTokenSupply. No wallet, no signing, no funds move.
"""
from __future__ import annotations

import json
import os
import urllib.request

DEFAULT_RPC = "https://api.mainnet-beta.solana.com"
BASE58 = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")


def looks_like_mint(text):
    return (isinstance(text, str) and 32 <= len(text) <= 44
            and all(c in BASE58 for c in text))


def _rpc(method, params, rpc_url, timeout=15.0):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": params}).encode()
    req = urllib.request.Request(
        rpc_url, data=body, headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode())
    if "error" in payload:
        raise RuntimeError(f"Solana RPC {method}: {payload['error']}")
    return payload["result"]


def holder_concentration(largest_ui_amounts, supply_ui):
    """Top-1 / top-10 share of supply from largest-account UI amounts."""
    if not supply_ui:
        return {"top1_pct": None, "top10_pct": None, "accounts_seen": 0}
    amounts = sorted((a or 0) for a in largest_ui_amounts)[::-1]
    return {
        "top1_pct": 100.0 * amounts[0] / supply_ui if amounts else None,
        "top10_pct": 100.0 * sum(amounts[:10]) / supply_ui if amounts else None,
        "accounts_seen": len(amounts),
    }


def check_mint(mint, mock=False, rpc_url=None):
    if mock:
        from .fixtures import MOCK_ONCHAIN
        data = MOCK_ONCHAIN.get(mint)
        if data is None:
            return {"mint": mint, "source": "mock (no RPC call)",
                    "exists": False, "flags": ["mint not found (mock)"]}
        out = json.loads(json.dumps(data))
        out.update({"mint": mint, "source": "mock (no RPC call)"})
        return out
    rpc_url = rpc_url or os.environ.get("SOLANA_RPC_URL", DEFAULT_RPC)
    out = {"mint": mint, "source": rpc_url, "exists": None, "flags": []}
    try:
        info = _rpc("getAccountInfo",
                    [mint, {"encoding": "jsonParsed"}], rpc_url)
        value = (info or {}).get("value")
        if not value:
            out.update({"exists": False,
                        "flags": ["mint account not found on Solana"]})
            return out
        parsed = value["data"]["parsed"]["info"]
        decimals = parsed["decimals"]
        supply_ui = int(parsed["supply"]) / (10 ** decimals)
        out.update({
            "exists": True, "decimals": decimals, "supply_ui": supply_ui,
            "mint_authority": parsed.get("mintAuthority"),
            "freeze_authority": parsed.get("freezeAuthority"),
        })
        if parsed.get("mintAuthority"):
            out["flags"].append("mint authority live")
        if parsed.get("freezeAuthority"):
            out["flags"].append("freeze authority live")
    except Exception as exc:
        out["flags"].append(f"mint RPC unavailable: {exc}")
        return out
    try:
        # Largest-accounts is a heavy call; public RPC 429s it often.
        # One polite retry, then degrade honestly.
        import time
        for attempt in range(2):
            try:
                largest = _rpc("getTokenLargestAccounts", [mint], rpc_url)
                break
            except Exception:
                if attempt == 1:
                    raise
                time.sleep(2)
        amounts = [a.get("uiAmount") for a in largest.get("value", [])]
        out["holders"] = holder_concentration(amounts, supply_ui)
    except Exception as exc:
        out["holders"] = {"top1_pct": None, "top10_pct": None,
                          "accounts_seen": 0}
        out["flags"].append(f"holder RPC unavailable: {exc}")
    return out
