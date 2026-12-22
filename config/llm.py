import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

DEFAULT_MODEL = "gemini-3.5-flash"

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

# None when no key is configured, so the app (and CI) can run on the
# other providers; provider_factory skips Gemini in that case.
client = (
    genai.Client(api_key=GOOGLE_API_KEY)
    if GOOGLE_API_KEY
    else None
)
