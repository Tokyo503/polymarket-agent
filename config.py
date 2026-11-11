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
ANALYZE_PER_CYCLE = 3            # markets sent to Claude per cycle (controls cost)
REANALYZE_AFTER_HOURS = 24

MODEL = "claude-opus-5-5"
EFFORT = "medium"
WEB_SEARCH_MAX_USES = 4

# Pricing (USD) used to charge the agent for its own thinking
PRICE_INPUT_PER_MTOK = 4.00
PRICE_OUTPUT_PER_MTOK = 20.00
PRICE_CACHE_READ_PER_MTOK = 0.20
PRICE_CACHE_WRITE_PER_MTOK = 5.00
PRICE_PER_WEB_SEARCH = 0.01

CYCLE_MINUTES = 10
STATE_FILE = "state.json"
DASHBOARD_FILE = "dashboard.html"
