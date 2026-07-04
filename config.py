"""
Thin client for DexScreener's free public API.

Docs (as of 2026): https://docs.dexscreener.com/api/reference
Base URL: https://api.dexscreener.com
No API key required. Be polite with rate limits (roughly 60-300 req/min
depending on endpoint) -- this client is deliberately conservative.
"""
import time
import requests

from config import CHAIN_ID, PUMPFUN_DEX_IDS, SEARCH_TERMS, HTTP_TIMEOUT, DEXSCREENER_BATCH_SIZE

BASE_URL = "https://api.dexscreener.com"


def _get(path, params=None):
    try:
        resp = requests.get(f"{BASE_URL}{path}", params=params, timeout=HTTP_TIMEOUT,
                             headers={"Accept": "*/*"})
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"[dexscreener] GET {path} failed: {e}")
        return None


def search_pairs(query):
    """Search DexScreener for pairs matching a free-text query. Capped ~30 results."""
    data = _get("/latest/dex/search", params={"q": query})
    if not data:
        return []
    return data.get("pairs") or []


def get_latest_token_profiles():
    """Latest promoted/updated token profiles across all chains."""
    data = _get("/token-profiles/latest/v1")
    return data or []


def get_latest_token_boosts():
    """Latest boosted tokens across all chains."""
    data = _get("/token-boosts/latest/v1")
    return data or []


def get_top_token_boosts():
    """Tokens with the most active boosts right now (tends to surface hyped tokens)."""
    data = _get("/token-boosts/top/v1")
    return data or []


def get_tokens_batch(mint_addresses):
    """Batch-fetch current pair data for up to ~30 token addresses at a time."""
    results = []
    for i in range(0, len(mint_addresses), DEXSCREENER_BATCH_SIZE):
        chunk = mint_addresses[i:i + DEXSCREENER_BATCH_SIZE]
        joined = ",".join(chunk)
        data = _get(f"/tokens/v1/{CHAIN_ID}/{joined}")
        if data:
            results.extend(data)
        time.sleep(0.3)  # be polite between chunked calls
    return results


def is_pumpfun_pair(pair):
    return (pair.get("chainId") == CHAIN_ID) and (pair.get("dexId") in PUMPFUN_DEX_IDS)


def discover_candidate_mints():
    """
    Combine search + boosts + profiles to build a pool of candidate Solana
    pump.fun/pumpswap token mints worth checking this cycle.
    Returns a dict mint -> {symbol, name, pair_address, dex_id, url}
    """
    candidates = {}

    for term in SEARCH_TERMS:
        for pair in search_pairs(term):
            if is_pumpfun_pair(pair):
                base = pair.get("baseToken", {})
                mint = base.get("address")
                if mint:
                    candidates[mint] = {
                        "symbol": base.get("symbol"),
                        "name": base.get("name"),
                        "pair_address": pair.get("pairAddress"),
                        "dex_id": pair.get("dexId"),
                        "url": pair.get("url"),
                    }
        time.sleep(0.3)

    for profile in get_latest_token_profiles():
        if profile.get("chainId") == CHAIN_ID:
            mint = profile.get("tokenAddress")
            if mint and mint not in candidates:
                candidates[mint] = {
                    "symbol": None,
                    "name": None,
                    "pair_address": None,
                    "dex_id": None,
                    "url": profile.get("url"),
                }

    for boost in get_latest_token_boosts() + get_top_token_boosts():
        if boost.get("chainId") == CHAIN_ID:
            mint = boost.get("tokenAddress")
            if mint and mint not in candidates:
                candidates[mint] = {
                    "symbol": None,
                    "name": None,
                    "pair_address": None,
                    "dex_id": None,
                    "url": boost.get("url"),
                }

    return candidates


def pick_best_pair_for_mint(pairs_for_mint):
    """Given all pairs DexScreener returns for a mint, pick the highest-liquidity one."""
    best = None
    best_liq = -1
    for p in pairs_for_mint:
        liq = (p.get("liquidity") or {}).get("usd") or 0
        if liq > best_liq:
            best_liq = liq
            best = p
    return best
