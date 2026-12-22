"""Configuration for the Genesis simulation."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "logs"
DB_DIR = DATA_DIR / "memory"

DATA_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)
DB_DIR.mkdir(exist_ok=True)

# World
WORLD_WIDTH = 64
WORLD_HEIGHT = 64
SEED = 42

# Simulation
TICKS_PER_DAY = 24
DAYS_PER_SEASON = 90
SEASONS = ["spring", "summer", "autumn", "winter"]

# Neural net
NET_INPUTS = 12
NET_HIDDEN = 8
ACTIONS = ["move_n", "move_s", "move_e", "move_w", "eat", "rest", "gather", "socialize", "flee", "explore"]
NET_OUTPUTS = len(ACTIONS)

# LLM
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Compressed time: 1 tick = N real seconds mapping; generations
TICKS_PER_GENERATION_TARGET = 2000

# Reproduction: cooldown keeps a generation from flooding the world in one lifetime
REPRO_COOLDOWN = 180       # ticks between offspring for the same parent
HUMAN_REPRO_PROB = 0.2
ANIMAL_REPRO_PROB = 0.08

# Population tiers
TIER1_CAP = 20  # full voice (hard cap on simultaneously living voices)
TIER2_CAP = 200
TIER3_CAP = 2000

# Bounded real-world actions (fixed list)
REAL_WORLD_ACTIONS = ["smart_light_toggle", "play_sound", "send_notification"]