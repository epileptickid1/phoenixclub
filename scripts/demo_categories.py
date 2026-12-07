"""Run a complete JSON category CRUD example against the isolated shop on port 18080."""
from pathlib import Path
from uuid import uuid4

import httpx
from dotenv import dotenv_values


def main():
    config = dotenv_values(Path(__file__).resolve().parents[1] / ".envs" / "test.env")
    if not config.get("TEST_ADMIN_PASSWORD"):
        raise SystemExit("Start the isolated shop using the instructions in docs/maintenance.md.")

    # HTTPX resolves relative paths against this base, including its /api prefix.
    with httpx.Client(base_url="http://127.0.0.1:18080/api/", timeout=15) as client:
        login = client.post("auth/login", json={
            "username": config["ADMIN_USERNAME"], "password": config["TEST_ADMIN_PASSWORD"],
        })
        login.raise_for_status()
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]

        name = f"API demo {uuid4().hex[:12]}"
        created = client.post("categories", json={"name": name})
        created.raise_for_status()
        category_id = created.json()["id"]
        resource = f"categories/{category_id}"
        try:
            print(f"POST /api/categories -> {created.status_code}", created.json())
            listing = client.get("categories")
            listing.raise_for_status()
            row = next(item for item in listing.json() if item["id"] == category_id)
            print(f"GET /api/categories -> {listing.status_code}", row)
            changed = client.put(resource, json={"name": f"{name} (edited)"})
            changed.raise_for_status()
            print(f"PUT /api/{resource} -> {changed.status_code}", changed.json())
        finally:
            deleted = client.delete(resource)
            deleted.raise_for_status()
            print(f"DELETE /api/{resource} -> {deleted.status_code}")


if __name__ == "__main__":
    main()
