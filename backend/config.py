import os

from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.environ.get("MONGO_DB", "sales")

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

# Attempts the self-healing loop gets before it gives up (PRD §6.4).
MAX_ATTEMPTS = int(os.environ.get("MAX_ATTEMPTS", "4"))

# Drop the schema-drift warnings from the system prompt, so the first attempt
# writes optimistic code and actually crashes. Use this to demo the repair loop.
NAIVE_PROMPT = os.environ.get("NAIVE_PROMPT", "false").lower() in ("1", "true", "yes")

MAX_COLLECTIONS = 8
SAMPLE_SIZE = 200
