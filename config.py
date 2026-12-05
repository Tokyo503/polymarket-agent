"""All agent rules in one place."""

STARTING_BALANCE = 50.0          # virtual dollars
MAX_POSITION_PCT = 0.06          # rule: max 6% of equity per trade
MIN_EDGE = 0.08                  # rule: only trade if mispricing > 8 percentage points
MIN_CONFIDENCE = "medium"        # low / medium / high

SCAN_LIMIT = 2000                # markets scanned per cycle
MIN_LIQUIDITY = 5_000            # USD
MIN_VOLUME_24H = 1_000           # USD
MAX_SPREAD = 0.04
MIN_DAYS_TO_END = 0.5
MAX_DAYS_TO_END = 45
PRICE_RANGE = (0.05, 0.95)       # skip near-certain markets
ANALYZE_PER_CYCLE = 2            # markets sent to the deep (expensive) analysis per cycle
SCREEN_BATCH = 40                # candidates the cheap model ranks per cycle before deep analysis
REANALYZE_AFTER_HOURS = 24       # markets the screener rejected come back after a day
REANALYZE_MIN_MOVE = 0.05        # a deep-analysed market is analysed again only after the price moves 5pt
REANALYZE_MAX_DAYS = 14          # ...or after two weeks

# --- Market focus (Polymarket tag slugs, e.g. politics, economy, geopolitics, crypto, tech, sports) ---
INCLUDE_TAGS = []                # empty = every category; override with --focus politics,economy
EXCLUDE_TAGS = ["games"]         # single sports matches: efficient lines, little edge from news research

# --- Cost control ---
MODEL = "claude-opus-5-5"        # deep analysis with web search
SCREEN_MODEL = "claude-haiku-5-5"  # cheap first pass that picks which markets deserve deep analysis
EFFORT = "medium"
WEB_SEARCH_MAX_USES = 3
MAX_API_SPEND_PER_DAY = 5.00     # hard daily cap on thinking costs (USD)
SURVIVAL_EQUITY_PCT = 0.5        # below 50% of start: survival mode, 1 deep analysis per cycle
SKIP_SCREEN_SCORE_BELOW = 6      # deep-analyze only markets the screener scores >= this (0-10)

# Pricing (USD) used to charge the agent for its own thinking
PRICE_INPUT_PER_MTOK = 4.00
PRICE_OUTPUT_PER_MTOK = 20.00
PRICE_CACHE_READ_PER_MTOK = 0.20
PRICE_CACHE_WRITE_PER_MTOK = 5.00
PRICE_PER_WEB_SEARCH = 0.01
SCREEN_PRICE_INPUT_PER_MTOK = 0.10
SCREEN_PRICE_OUTPUT_PER_MTOK = 0.50

CYCLE_MINUTES = 10
STATE_FILE = "state.json"
DASHBOARD_FILE = "dashboard.html"

# --- Sum-of-prices arbitrage (negRisk events) ---
ARB_ENABLED = True
ARB_SCAN_EVENTS = 8000          # cap; in practice every event resolving within ARB_MAX_DAYS
ARB_MIN_PROFIT_PCT = 0.01        # after fees
ARB_MAX_DAYS = 90                # capital is locked until resolution
ARB_EXCLUDE_TAG_IDS = [100639, 102127]  # single sports games and crypto up-or-down: floods of short
                                 # binary markets that crowd out the multi-outcome events
ARB_MAX_PROFIT_PCT = 0.10          # bigger gaps are almost always a parsing or rules surprise:
                                 # logged as suspicious, never traded
ARB_UNIVERSE_MAX_AGE_H = 24       # rebuild the list of candidate groups once a day
ARB_MIN_ANNUALIZED = 0.15        # and the lock must pay at least 15% a year (e.g. 1% needs <= 24 days)
ARB_MAX_PCT = 0.20               # max share of equity per basket (resolution/dispute risk)
ARB_MIN_DEPTH_BASKETS = 1        # top-of-book must cover at least this many baskets

# --- Ensemble forecasting (NeurIPS 2024, Halawi et al.: median of several samples is better calibrated) ---
ENSEMBLE_SAMPLES = 3             # deep-analysis samples per market; median is used. 1 = single call

# --- Blind forecasting: Claude does not see the market price (set per profile) ---
BLIND = False

# --- Free forecaster (profile "freecast", 2026-12-05): Gemini free key + Groq free, $0 per call ---
FREE_BRAIN = False               # set by the profile; needs GEMINI_FREE_API_KEY and/or GROQ_API_KEY
FREE_GEMINI_MODEL = "gemini-3.5-flash-lite"   # override with the GEMINI_FREE_MODEL environment variable
FREE_GROQ_MODEL = "openai/gpt-oss-120b"
FREE_MIN_GAP_MIN = 55            # think at most about once an hour (the loop cycles every 5 minutes)
FREE_MAX_ESTIMATES_PER_DAY = 20  # stays far below the free daily caps the video fleet also uses
