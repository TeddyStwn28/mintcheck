"""Plain-language verdict engine.

Six questions a non-expert actually asks before swapping, each answered
from CoinGecko + Solana data, each with the raw figure beside it:
  1. Is this even a known token?        (CoinGecko listing)
  2. Can the team print more / freeze me? (mint/freeze authority)
  3. Can I get out?                      (DEX liquidity + exit slippage)
  4. Who holds it?                       (top-1 / top-10 concentration)
  5. Are people rushing for the exit?    (buy vs sell tx, 24h move)
  6. How old / how thin is the market?   (pool age, volume vs mcap)

Score 0-100 (higher = safer). This is a risk check, not financial advice.
"""
from __future__ import annotations

from datetime import datetime, timezone


def _f(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def exit_slippage_pct(trade_usd, reserve_usd):
    """Rough constant-product price impact selling `trade_usd` into a pool
    whose total reserve is `reserve_usd` (half assumed on the token side).
    Deliberately simple and labelled an estimate."""
    if not reserve_usd or reserve_usd <= 0:
        return None
    side = reserve_usd / 2.0
    return 100.0 * trade_usd / (side + trade_usd)


def pool_stats(pools):
    reserve = buys = sells = volume = 0.0
    oldest = None
    names = []
    for pool in pools or []:
        a = pool.get("attributes", {})
        reserve += _f(a.get("reserve_in_usd")) or 0
        volume += _f((a.get("volume_usd") or {}).get("h24")) or 0
        tx = (a.get("transactions") or {}).get("h24") or {}
        buys += tx.get("buys") or 0
        sells += tx.get("sells") or 0
        if a.get("name"):
            names.append(a["name"])
        created = a.get("pool_created_at")
        if created:
            try:
                dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                oldest = dt if oldest is None or dt < oldest else oldest
            except ValueError:
                pass
    age_days = None
    if oldest:
        age_days = (datetime.now(timezone.utc) - oldest).days
    return {"reserve_usd": reserve, "volume24h_usd": volume,
            "buys24h": int(buys), "sells24h": int(sells),
            "pool_count": len(pools or []), "pool_names": names[:4],
            "oldest_pool_age_days": age_days}


def judge(coin, pools, onchain):
    """Return {score, label, checks:[{question, status, plain, figure}]}.
    status: ok | warn | bad | unknown. Unknown never counts as safe."""
    checks = []
    score = 100

    def add(question, status, plain, figure, penalty):
        nonlocal score
        checks.append({"question": question, "status": status,
                       "plain": plain, "figure": figure})
        score -= penalty

    md = (coin or {}).get("market_data") or {}
    price = _f((md.get("current_price") or {}).get("usd"))
    mcap = _f((md.get("market_cap") or {}).get("usd"))
    vol = _f((md.get("total_volume") or {}).get("usd"))
    ch24 = _f(md.get("price_change_percentage_24h"))
    stats = pool_stats(pools)

    # 1. Known token?
    if coin:
        rank = coin.get("market_cap_rank")
        add("Is this a known token?", "ok",
            f"Listed on CoinGecko as {coin.get('name')} "
            f"({str(coin.get('symbol','')).upper()})"
            + (f", rank #{rank}." if rank else "."),
            f"mcap ${mcap:,.0f}" if mcap else "mcap n/a",
            0 if (rank or 9999) <= 500 else 4)
    else:
        add("Is this a known token?", "bad",
            "Not listed on CoinGecko. Brand-new or obscure tokens are "
            "where most rugs live — verify the mint from the project's "
            "official links, not from a chat message.",
            "no CoinGecko listing", 25)

    # 2. Authorities
    if onchain.get("exists") is False:
        add("Can the team print more or freeze me?", "bad",
            "This mint account does not exist on Solana. Wrong address, "
            "or not a Solana token at all.", "mint not found", 60)
    elif onchain.get("exists") is None:
        add("Can the team print more or freeze me?", "unknown",
            "Could not reach Solana RPC to check mint/freeze authority. "
            "Treat as unverified, not as safe.", "RPC unavailable", 10)
    else:
        mint_auth = onchain.get("mint_authority")
        freeze_auth = onchain.get("freeze_authority")
        if mint_auth and freeze_auth:
            add("Can the team print more or freeze me?", "bad",
                "Both mint AND freeze authority are still live: the team "
                "can create unlimited new tokens and freeze your wallet's "
                "tokens so you cannot sell.", "mint+freeze live", 35)
        elif mint_auth:
            add("Can the team print more or freeze me?", "bad",
                "Mint authority is still live: more supply can be created "
                "at any time, diluting you.", "mint live", 22)
        elif freeze_auth:
            add("Can the team print more or freeze me?", "warn",
                "Freeze authority is still live: holders can be frozen "
                "and blocked from selling.", "freeze live", 14)
        else:
            add("Can the team print more or freeze me?", "ok",
                "Mint and freeze authority are both renounced. Supply "
                "cannot inflate and you cannot be frozen.",
                "both renounced", 0)

    # 3. Liquidity / exit
    reserve = stats["reserve_usd"]
    slip100 = exit_slippage_pct(100, reserve)
    slip1000 = exit_slippage_pct(1000, reserve)
    if reserve >= 500_000:
        add("Can I get out?", "ok",
            "Deep DEX liquidity. A normal-size sell should barely move "
            "the price.",
            f"reserve ${reserve:,.0f}, est. impact $100 sell "
            f"{slip100:.2f}% / $1,000 sell {slip1000:.2f}%", 0)
    elif reserve >= 50_000:
        add("Can I get out?", "warn",
            "Moderate liquidity. Small trades are fine; size up carefully "
            "and expect slippage on exit.",
            f"reserve ${reserve:,.0f}, est. impact $100 sell "
            f"{slip100:.1f}% / $1,000 sell {slip1000:.1f}%", 10)
    elif reserve > 0:
        add("Can I get out?", "bad",
            "Very thin liquidity. Even a small sell moves the price hard, "
            "and if the pool is pulled you may not be able to exit at all.",
            f"reserve ${reserve:,.0f}, est. impact $100 sell "
            f"{slip100:.1f}% / $1,000 sell {slip1000:.1f}%", 18)
    else:
        add("Can I get out?", "unknown",
            "No DEX pool data returned. If you cannot see liquidity, "
            "assume exiting will be hard.",
            "no pool data", 15)

    # 4. Holders
    holders = onchain.get("holders") or {}
    top1, top10 = holders.get("top1_pct"), holders.get("top10_pct")
    if top10 is None:
        add("Who holds it?", "unknown",
            "Holder concentration could not be read from Solana RPC.",
            "holders n/a", 6)
    elif top10 >= 70 or (top1 or 0) >= 40:
        add("Who holds it?", "bad",
            "A handful of wallets hold most of the supply. One sell from "
            "them can crash the price — or they are the exit liquidity "
            "trap.", f"top1 {top1:.1f}%, top10 {top10:.1f}% of supply", 22)
    elif top10 >= 40:
        add("Who holds it?", "warn",
            "Supply is fairly concentrated in the top wallets. Their "
            "selling would hurt.",
            f"top1 {top1:.1f}%, top10 {top10:.1f}% of supply", 10)
    else:
        add("Who holds it?", "ok",
            "No single wallet dominates supply.",
            f"top1 {top1:.1f}%, top10 {top10:.1f}% of supply", 0)

    # 5. Sell pressure
    buys, sells = stats["buys24h"], stats["sells24h"]
    if buys + sells == 0:
        add("Are people rushing for the exit?", "unknown",
            "No 24h DEX transaction data returned.", "tx n/a", 5)
    elif sells >= 2 * max(buys, 1):
        add("Are people rushing for the exit?", "bad",
            "Sells heavily outnumber buys in the last 24h — people are "
            "heading for the door.",
            f"{buys} buys vs {sells} sells (24h)"
            + (f", price {ch24:+.1f}% 24h" if ch24 is not None else ""), 10)
    elif sells > buys * 1.3 or (ch24 is not None and ch24 <= -25):
        add("Are people rushing for the exit?", "warn",
            "More selling than buying recently. You may be catching a "
            "falling knife.",
            f"{buys} buys vs {sells} sells (24h)"
            + (f", price {ch24:+.1f}% 24h" if ch24 is not None else ""), 7)
    else:
        add("Are people rushing for the exit?", "ok",
            "Buy/sell flow looks balanced.",
            f"{buys} buys vs {sells} sells (24h)"
            + (f", price {ch24:+.1f}% 24h" if ch24 is not None else ""), 0)

    # 6. Age / thin market
    age = stats["oldest_pool_age_days"]
    if stats["pool_count"] == 0:
        add("How new is this?", "unknown",
            "No DEX pool data returned, so pool age is unverified.",
            "age n/a, 0 pool(s)", 5)
    elif age is not None and age < 7:
        add("How new is this?", "warn",
            f"Oldest DEX pool is only {age} day(s) old. New pools are "
            "unproven and easiest to rug.",
            f"pool age {age}d, {stats['pool_count']} pool(s)", 5)
    elif mcap and vol is not None and vol / mcap < 0.01:
        add("How new is this?", "warn",
            "24h volume is under 1% of market cap — a quiet, thin market "
            "where prices can be pushed around.",
            f"vol/mcap {100*vol/mcap:.2f}%", 6)
    else:
        add("How new is this?", "ok",
            "Pool has some history and trading activity.",
            (f"pool age {age}d" if age is not None else "age n/a")
            + f", {stats['pool_count']} pool(s)", 0)

    score = max(0, min(100, score))
    if onchain.get("exists") is False:
        label = "⛔ Not a real Solana mint"
    elif score >= 80:
        label = "🟢 Looks OK — still verify the mint"
    elif score >= 55:
        label = "🟡 Caution — know what you're buying"
    elif score >= 35:
        label = "🟠 High risk"
    else:
        label = "🔴 Avoid — rug-shaped"
    return {"score": score, "label": label, "checks": checks,
            "pool_stats": stats,
            "market": {"price_usd": price, "market_cap_usd": mcap,
                       "volume24h_usd": vol, "change24h_pct": ch24}}
