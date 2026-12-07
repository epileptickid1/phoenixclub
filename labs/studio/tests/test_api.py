import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient

from server.app import COOKIE, create_app


ORIGIN = "http://127.0.0.1:18101"


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.database = Path(tmp) / "studio.sqlite3"
        self.client = self.enterContext(TestClient(create_app(self.database)))
        self.anna = self.login("anna", "orbit-anna")
        self.oleh = self.login("oleh", "orbit-oleh")

    def login(self, user, password):
        response = self.client.post("/api/session", json={"name": user, "password": password}, headers={"Origin": ORIGIN})
        self.assertEqual(response.status_code, 200)
        token = response.cookies.get(COOKIE)
        self.client.cookies.clear()
        return {"Origin": ORIGIN, "Cookie": f"{COOKIE}={token}"}

    def snapshot(self, headers=None, room="orbit"):
        return self.client.get(f"/api/rooms/{room}", headers=headers or self.anna)

    def change(self, action, headers=None, room="orbit"):
        return self.post({"request_id": str(uuid4()), "client_id": str(uuid4()), "action": action}, headers, room)

    def post(self, job, headers=None, room="orbit"):
        return self.client.post(f"/api/rooms/{room}/changes", headers=headers or self.anna, json=job)

    def test_session_origin_revocation_and_tenant_boundaries(self):
        self.assertEqual(self.client.get("/api/rooms/orbit").status_code, 401)
        self.assertEqual(self.client.post("/api/session", json={"name": "anna", "password": "orbit-anna"}).status_code, 403)
        self.assertEqual(self.snapshot({**self.anna, "Origin": "https://invalid.example"}).status_code, 403)
        self.assertEqual(self.client.post("/api/session", headers={"Origin": ORIGIN}, json={"name": "anna", "password": "wrong"}).status_code, 401)
        iryna = self.login("iryna", "harbor-iryna")
        self.assertEqual(self.snapshot(iryna, "harbor").status_code, 200)
        self.assertEqual(self.snapshot(iryna).status_code, 403)
        self.assertEqual(self.snapshot(self.anna, "harbor").status_code, 403)
        self.assertEqual(self.change({"type": "set_plan", "plan": "premium", "base_plan": 0}, iryna).status_code, 403)
        self.assertEqual(self.change({"type": "set_plan", "plan": "premium", "base_plan": 0}, room="harbor").status_code, 403)
        self.assertEqual(self.client.delete("/api/session", headers=self.anna).status_code, 204)
        self.assertEqual(self.snapshot().status_code, 401)

    def test_write_gate_board_privacy_and_persistence(self):
        shape = {"type": "add_shape", "shape_id": str(uuid4()), "tool": "arrow", "color": "#245db2", "points": [[10, 15], [80, 100]]}
        upgrade = {"type": "set_plan", "plan": "premium", "base_plan": 0}
        self.assertIsNone(self.snapshot().json()["board"])
        self.assertEqual(self.change(shape, self.oleh).json()["detail"], "premium_required")
        self.assertEqual(self.change(upgrade, self.oleh).json()["detail"], "plan_forbidden")
        self.assertEqual(self.change(upgrade).status_code, 200)
        self.assertEqual(self.change(shape, self.oleh).status_code, 200)
        self.assertEqual(self.change({"type": "remove_shape", "shape_id": shape["shape_id"]}).json()["detail"], "shape_forbidden")
        self.assertEqual(self.change({"type": "set_plan", "plan": "basic", "base_plan": 1}).status_code, 200)
        self.assertIsNone(self.snapshot(self.oleh).json()["board"])
        self.assertNotIn("add_shape", [event["action"] for event in self.snapshot(self.oleh).json()["events"]])
        self.assertEqual(self.change({**upgrade, "base_plan": 3}).status_code, 200)
        with TestClient(create_app(self.database)) as restarted:
            board = restarted.get("/api/rooms/orbit", headers=self.oleh).json()["board"]
        self.assertEqual(board[0]["points"], shape["points"])

    def test_concurrent_edits_conflict_and_idempotent_replay(self):
        blocks = self.snapshot().json()["blocks"]

        def edit(block, text):
            return {"type": "edit_block", "block_id": block["id"], "format": block["format"], "base_revision": block["revision"], "text": text}

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = [executor.submit(self.change, edit(blocks[0], "Первинне оновлення"), self.anna),
                       executor.submit(self.change, edit(blocks[1], "Незалежне оновлення"), self.oleh)]
            self.assertEqual([item.result().status_code for item in results], [200, 200])
        response = self.change(edit(blocks[0], "Застарілий варіант"), self.oleh)
        self.assertEqual((response.status_code, response.json()["detail"]), (409, "block_changed"))
        current = self.snapshot().json()
        self.assertEqual([item["text"] for item in current["blocks"][:2]], ["Первинне оновлення", "Незалежне оновлення"])

        move = {"type": "move_block", "block_id": blocks[2]["id"], "before_id": blocks[0]["id"], "base_order": current["order_version"]}
        job = {"request_id": str(uuid4()), "client_id": str(uuid4()), "action": move}
        first = self.post(job).json()
        replay = self.post(job).json()
        self.assertEqual((first["version"], replay["version"]), (3, 3))
        self.assertEqual(replay["state"]["blocks"][0]["id"], blocks[2]["id"])
        self.assertEqual(self.change(move, self.oleh).json()["detail"], "order_changed")
        self.assertEqual(self.post({**job, "action": {**move, "before_id": None}}).json()["detail"], "idempotency_conflict")

    def test_validation_and_request_limit(self):
        bad_shape = {"type": "add_shape", "shape_id": str(uuid4()), "tool": "box", "color": "#245db2", "points": [[-1, 0], [2, 2]]}
        self.assertEqual(self.change(bad_shape).status_code, 422)
        self.assertEqual(self.client.post("/api/rooms/orbit/changes", headers={**self.anna, "Content-Type": "application/json"}, content=b" " * 25000).status_code, 413)
        self.assertEqual(self.snapshot().json()["version"], 0)


if __name__ == "__main__":
    unittest.main()
