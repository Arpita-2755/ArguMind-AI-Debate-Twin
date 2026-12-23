"""
End-to-end smoke test against a running stack (CI: nginx on :8080 in
front of the API with the scripted AI). Stdlib + httpx only, so it runs
outside the project's environment:

    python scripts/smoke_test.py http://localhost:8080
    SMOKE_API_ONLY=1 python scripts/smoke_test.py http://127.0.0.1:8000
"""

import json
import os
import sys
import time
import uuid

import httpx


BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8080"
API = f"{BASE}/api/v1"


def check(condition, message):
    if not condition:
        raise SystemExit(f"SMOKE FAIL: {message}")
    print(f"ok  {message}")


def events(client, debate_id):
    """Read the SSE stream to its 'done' event; returns event names."""

    names = []
    with client.stream("GET", f"{API}/debates/{debate_id}/events", timeout=120) as response:
        check(response.status_code == 200, "events stream opens")
        check(response.headers["content-type"].startswith("text/event-stream"), "events are SSE")
        name = None
        for line in response.iter_lines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                names.append(name)
                if name == "done":
                    return names, json.loads(line[6:])
    raise SystemExit("SMOKE FAIL: stream ended without 'done'")


def main():

    with httpx.Client(timeout=30) as client:

        check(client.get(f"{BASE}/health").json() == {"status": "ok", "database": "ok"}, "health reaches the database")
        check(client.get(f"{BASE}/health/live").status_code == 200, "liveness")

        # SMOKE_API_ONLY=1 checks an API without the nginx frontend.
        if not os.getenv("SMOKE_API_ONLY"):
            page = client.get(f"{BASE}/debates/some-id")
            check(page.status_code == 200 and '<div id="root">' in page.text, "SPA route serves index.html")
            check(page.headers.get("x-frame-options") == "DENY", "security headers on the SPA")

        email = f"smoke-{uuid.uuid4()}@example.test"
        token = client.post(f"{API}/auth/register", json={
            "email": email, "password": "smoke test password", "display_name": "Smoke",
        }).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        check(client.get(f"{API}/auth/me").json()["email"] == email, "register and /me")

        debate = client.post(f"{API}/debates", json={
            "topic": "Should AI replace software engineers?", "side": "for", "rounds": 1,
        })
        check(debate.status_code == 202, "debate accepted")
        debate_id = debate.json()["id"]

        _, done = events(client, debate_id)
        check(done["status"] == "awaiting_argument", "planned (events through the proxy)")

        turn = client.post(f"{API}/debates/{debate_id}/turns", json={
            "argument": "Copilot writes 95 percent of code, so engineers are being replaced.",
        })
        check(turn.status_code == 202, "turn accepted")

        names, done = events(client, debate_id)
        check(done["status"] == "completed", f"turn and judging completed ({len(names)} events)")

        detail = client.get(f"{API}/debates/{debate_id}").json()
        round_one = detail["rounds"][0]
        check(round_one["opponent_argument"], "opponent replied")
        check(round_one["fact_check"]["checks"], "fact check stored")
        check(any(t["tool_name"] == "web_search" for t in round_one["tools_used"]), "tool call recorded")
        check(detail["result"]["judge"]["winner"], "judged")

        for _ in range(40):
            profile = client.get(f"{API}/profile").json()
            if profile["debates_since_profile"] == 0:
                break
            time.sleep(0.5)
        check(profile["profile"] is not None and profile["debates_completed"] == 1, "profile rebuilt")
        check(client.get(f"{API}/profile/memories").json()["total"] > 0, "memories saved")

    print("SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
