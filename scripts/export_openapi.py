"""
Write the API's OpenAPI spec for the frontend's generated types.

    python -m scripts.export_openapi          (then: cd frontend && npm run gen:api)
"""

import json
from pathlib import Path

from app.main import app


OUTPUT = Path(__file__).resolve().parent.parent / "frontend" / "openapi.json"


if __name__ == "__main__":
    OUTPUT.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT}")
