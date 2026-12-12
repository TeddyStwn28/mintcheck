"""CoinGecko client for MintCheck (stdlib only).

Two CoinGecko surfaces, both core to the verdict:
  - GET /coins/solana/contract/{mint}      -> identity + market data
  - GET /onchain/networks/solana/tokens/{mint}/pools
        (GeckoTerminal data via CoinGecko) -> DEX liquidity, buy/sell
        transaction counts, pool age

Mock mode returns labelled fixture data, no network.
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

DEMO_HOST = "https://api.coingecko.com/api/v3"
PRO_HOST = "https://pro-api.coingecko.com/api/v3"


class CoinGeckoError(RuntimeError):
    pass


class CoinGecko:
    def __init__(self, api_key=None, mock=False, timeout=20.0):
        self.api_key = api_key if api_key is not None else os.environ.get(
            "COINGECKO_API_KEY", "")
        self.mock = mock or os.environ.get("MINTCHECK_MOCK") == "1"
        self.timeout = timeout
        plan = os.environ.get("COINGECKO_PLAN", "analyst").lower()
        self.pro = plan in ("analyst", "lite", "pro", "enterprise")
        self.host = PRO_HOST if (self.api_key and self.pro) else DEMO_HOST
        self.calls = []

    def _get(self, path, params=None):
        url = f"{self.host}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        self.calls.append(url)
        headers = {"accept": "application/json",
                   "user-agent": "mintcheck-preswap/1.0"}
        if self.api_key:
            headers["x-cg-pro-api-key" if self.pro
                    else "x-cg-demo-api-key"] = self.api_key
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise CoinGeckoError(f"GET {path} failed: {exc}") from exc

    def coin_by_mint(self, mint):
        """Identity + market data for a Solana mint, or None if unlisted."""
        if self.mock:
            from .fixtures import MOCK_COINS
            self.calls.append(f"mock://coins/solana/contract/{mint}")
            coin = MOCK_COINS.get(mint)
            return json.loads(json.dumps(coin)) if coin else None
        try:
            return self._get(f"/coins/solana/contract/{mint}", {
                "localization": "false", "tickers": "false",
                "market_data": "true", "community_data": "false",
                "developer_data": "false", "sparkline": "false"})
        except CoinGeckoError as exc:
            if "404" in str(exc):
                return None  # not listed on CoinGecko — itself a signal
            raise

    def token_pools(self, mint):
        """DEX pools for this mint (GeckoTerminal via CoinGecko onchain)."""
        if self.mock:
            from .fixtures import MOCK_POOLS
            self.calls.append(
                f"mock://onchain/networks/solana/tokens/{mint}/pools")
            return json.loads(json.dumps(MOCK_POOLS.get(mint, [])))
        data = self._get(
            f"/onchain/networks/solana/tokens/{mint}/pools",
            {"page": 1})
        return data.get("data", [])
