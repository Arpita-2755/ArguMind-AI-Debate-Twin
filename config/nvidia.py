import os

from dotenv import load_dotenv

load_dotenv()

NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")

# openai/gpt-oss-20b was retired on 18 Nov 2026 (410 Gone).
NVIDIA_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"

# The free NIM endpoint can hang for minutes; fail fast so the router falls back.
NVIDIA_TIMEOUT_SECONDS = 60