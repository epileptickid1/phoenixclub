from pathlib import Path

import httpx
import pytest
from dotenv import dotenv_values


@pytest.fixture(scope="session")
def admin():
    # All API modules share one staff login against the isolated shop.
    config = dotenv_values(Path(__file__).resolve().parents[2] / ".envs" / "test.env")
    with httpx.Client(base_url="http://127.0.0.1:18080/api", timeout=30) as client:
        response = client.post("/auth/login", json={
            "username": config["ADMIN_USERNAME"], "password": config["TEST_ADMIN_PASSWORD"],
        })
        response.raise_for_status()
        client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
        yield client
