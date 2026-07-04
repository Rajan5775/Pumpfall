import os

# --- Chain / DEX scope (v1 = Solana pump.fun / pumpswap only) ---
CHAIN_ID = "solana"
PUMPFUN_DEX_IDS = {"pumpfun", "pumpswap"}  # dexId values DexScreener uses for pump.fun pairs

# --- Discovery ---
# Search terms polled periodically against DexScreener's search endpoint to surface
# active/trending pump.fun pairs (search results are capped ~30 per query by DexScreener,
# so we rotate several terms plus the boosts/profiles feeds to widen coverage).
SEARCH_TERMS = ["pump", "solana", "sol"]

# --- Watchlist promotion threshold ---
# A token gets added to the permanent watchlist once its market cap is observed
# at or above this value. Once on the watchlist it keeps being polled forever
# (or until you archive it), so we can later see it "fall" without needing to
# have caught its exact peak moment.
WATCHLIST_ENTRY_MCAP_USD = 200_000

# --- Default "fallen giant" filter shown on the dashboard (editable in the UI) ---
DEFAULT_PEAK_MIN_USD = 1_000_000
DEFAULT_CURRENT_MAX_USD = 50_000

# --- Polling ---
POLL_INTERVAL_SECONDS = int(os.environ.get("POLL_INTERVAL_SECONDS", 5 * 60))  # 5 min default
DEXSCREENER_BATCH_SIZE = 30  # DexScreener's /tokens/v1 endpoint accepts ~30 addresses per call
HTTP_TIMEOUT = 15

# --- Storage ---
DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(__file__), "pumpfall.db"))

# --- Site auth (very basic password gate since this is for personal use) ---
SITE_PASSWORD = os.environ.get("SITE_PASSWORD", "changeme")
SESSION_SECRET = os.environ.get("SESSION_SECRET", "dev-secret-change-me")
