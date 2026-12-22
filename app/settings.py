import os
import secrets

from dotenv import load_dotenv

load_dotenv()


API_PREFIX = "/api/v1"

# Signs the JWTs. Must be set (and kept secret) in any shared or
# deployed environment. Without it, a random key is generated at
# start-up, so tokens stop working whenever the server restarts.
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or ""
JWT_SECRET_IS_EPHEMERAL = not JWT_SECRET_KEY

if JWT_SECRET_IS_EPHEMERAL:
    JWT_SECRET_KEY = secrets.token_urlsafe(48)
elif len(JWT_SECRET_KEY) < 32:
    raise RuntimeError(
        "JWT_SECRET_KEY must be at least 32 characters. Generate one with: "
        "python -c \"import secrets; print(secrets.token_urlsafe(48))\""
    )

JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "120"))

# Browser origins allowed to call the API (the Phase 5 frontend).
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://localhost:3000",
    ).split(",")
    if origin.strip()
]

# Debate limits: each round costs several free-tier LLM calls.
MIN_ROUNDS = 1
MAX_ROUNDS = 5
DEFAULT_ROUNDS = 3
MAX_ARGUMENT_CHARS = 3000
MAX_TOPIC_CHARS = 200
MAX_DEBATES_PER_DAY = int(os.getenv("MAX_DEBATES_PER_DAY", "20"))

# Background worker threads running debate jobs.
DEBATE_WORKERS = int(os.getenv("DEBATE_WORKERS", "2"))
