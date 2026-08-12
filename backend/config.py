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

# /ask can cost MAX_ATTEMPTS model calls per question, so it gets a ceiling:
# per caller, and across all callers. Set either to 0 to disable that half.
RATE_LIMIT_ASK_PER_MINUTE = int(os.environ.get("RATE_LIMIT_ASK_PER_MINUTE", "6"))
RATE_LIMIT_ASK_GLOBAL_PER_MINUTE = int(os.environ.get("RATE_LIMIT_ASK_GLOBAL_PER_MINUTE", "30"))

# Only enable behind a proxy you control — clients can forge X-Forwarded-For and
# hand themselves a fresh rate-limit bucket on every request.
RATE_LIMIT_TRUST_FORWARDED = os.environ.get("RATE_LIMIT_TRUST_FORWARDED", "false").lower() in ("1", "true", "yes")
