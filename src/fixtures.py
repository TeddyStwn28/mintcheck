"""Deterministic MOCK fixtures — labelled, offline demo/tests only.

These are invented numbers for three invented tokens. They are NOT live
market data and every surface that uses them says MOCK.
"""

HEALTHY = "GoodCat111111111111111111111111111111111"
RISKY = "RiskyMoon1111111111111111111111111111111"
RUG = "RugPu11111111111111111111111111111111111"

MOCK_COINS = {
    HEALTHY: {
        "id": "mock-good-cat", "name": "Good Cat (MOCK)",
        "symbol": "gcat", "market_cap_rank": 142,
        "categories": ["Meme"],
        "market_data": {
            "current_price": {"usd": 0.012},
            "market_cap": {"usd": 118_000_000},
            "total_volume": {"usd": 9_400_000},
            "price_change_percentage_24h": 3.2,
            "price_change_percentage_7d": -6.0,
            "ath_change_percentage": {"usd": -41.0},
            "circulating_supply": 9_800_000_000,
            "total_supply": 10_000_000_000,
            "max_supply": 10_000_000_000,
        },
    },
    RISKY: {
        "id": "mock-risky-moon", "name": "Risky Moon (MOCK)",
        "symbol": "rmoon", "market_cap_rank": 1900,
        "categories": ["Meme"],
        "market_data": {
            "current_price": {"usd": 0.0004},
            "market_cap": {"usd": 1_900_000},
            "total_volume": {"usd": 210_000},
            "price_change_percentage_24h": -18.5,
            "price_change_percentage_7d": 64.0,
            "ath_change_percentage": {"usd": -72.0},
            "circulating_supply": 4_750_000_000,
            "total_supply": 10_000_000_000,
            "max_supply": None,
        },
    },
    # RUG deliberately absent: not listed on CoinGecko.
}


def _pool(name, reserve, vol, buys, sells, created, dex="raydium"):
    return {"id": f"solana_{name}", "type": "pool",
            "attributes": {
                "name": name, "reserve_in_usd": str(reserve),
                "volume_usd": {"h24": str(vol)},
                "transactions": {"h24": {"buys": buys, "sells": sells}},
                "pool_created_at": created},
            "relationships": {"dex": {"data": {"id": dex}}}}


MOCK_POOLS = {
    HEALTHY: [
        _pool("GCAT / SOL", 2_400_000, 3_100_000, 4200, 3900,
              "2025-06-01T00:00:00Z"),
        _pool("GCAT / USDC", 900_000, 800_000, 900, 850,
              "2025-07-01T00:00:00Z", "orca"),
    ],
    RISKY: [
        _pool("RMOON / SOL", 38_000, 190_000, 300, 720,
              "2026-12-10T00:00:00Z"),
    ],
    RUG: [
        _pool("RUG / SOL", 4_500, 60_000, 40, 310,
              "2026-12-12T00:00:00Z"),
    ],
}

MOCK_ONCHAIN = {
    HEALTHY: {"exists": True, "decimals": 6,
               "supply_ui": 10_000_000_000.0,
               "mint_authority": None, "freeze_authority": None,
               "holders": {"top1_pct": 4.1, "top10_pct": 18.0,
                           "accounts_seen": 20},
               "flags": []},
    RISKY: {"exists": True, "decimals": 6,
            "supply_ui": 10_000_000_000.0,
            "mint_authority": None,
            "freeze_authority": "MockFreezeAuthority111111111111111111",
            "holders": {"top1_pct": 16.0, "top10_pct": 47.0,
                        "accounts_seen": 20},
            "flags": ["freeze authority live"]},
    RUG: {"exists": True, "decimals": 6,
          "supply_ui": 1_000_000_000.0,
          "mint_authority": "MockMintAuthority11111111111111111111",
          "freeze_authority": "MockFreezeAuthority111111111111111111",
          "holders": {"top1_pct": 58.0, "top10_pct": 91.0,
                      "accounts_seen": 20},
          "flags": ["mint authority live", "freeze authority live"]},
}

DEMO_MINTS = [("healthy example", HEALTHY),
              ("risky example", RISKY),
              ("rug-shaped example", RUG)]
