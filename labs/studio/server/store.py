import hmac
import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path


ROOMS = {"orbit": "Орбіта", "harbor": "Гавань"}
USERS = {
    "anna": ("Анна", "orbit-anna", "orbit", "owner"),
    "oleh": ("Олег", "orbit-oleh", "orbit", "member"),
    "iryna": ("Ірина", "harbor-iryna", "harbor", "owner"),
}
SESSION_SECONDS = 8 * 3600
ENTITLEMENTS = {"basic": (), "premium": ("board",)}
EVENT_LIMIT = 32
RETRY_HISTORY = 2048


class StudioError(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code


def new_room(room: str) -> dict:
    if room == "orbit":
        title = "План командної зустрічі"
        paragraph = "Зберімо **теми для обговорення** перед п’ятницею."
        bullets = "Підготувати порядок денний\nНамалювати схему в спільній дошці"
    else:
        title = "Ідеї команди «Гавань»"
        paragraph = "Тут зберігаються нотатки учасників «Гавані»."
        bullets = "Записати пропозиції\nВибрати тему наступної зустрічі"
    texts = [("heading", title), ("paragraph", paragraph), ("bullets", bullets)]
    return {
        "version": 0,
        "order_version": 0,
        "plan_version": 0,
        "plan": "basic",
        "blocks": [
            {"id": f"00000000-0000-4000-8000-{index:012d}", "format": format_, "text": value, "revision": 0}
            for index, (format_, value) in enumerate(texts, start=1)
        ],
        "board": [],
        "events": [],
    }


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.keepalive = None

    @contextmanager
    def connection(self):
        connection = sqlite3.connect(self.path, timeout=12)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA synchronous = NORMAL")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.keepalive = sqlite3.connect(self.path, timeout=12, check_same_thread=False)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript("""
                BEGIN;
                CREATE TABLE IF NOT EXISTS room (id TEXT PRIMARY KEY, state TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS session (token TEXT PRIMARY KEY, user TEXT NOT NULL, expires INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS receipt (
                    room TEXT NOT NULL, user TEXT NOT NULL, id TEXT NOT NULL, fingerprint TEXT NOT NULL,
                    version INTEGER NOT NULL, PRIMARY KEY (room, user, id)
                );
                CREATE INDEX IF NOT EXISTS receipt_version ON receipt(room, version);
            """)
            for room in ROOMS:
                db.execute("INSERT OR IGNORE INTO room VALUES (?, ?)", (room, json.dumps(new_room(room), ensure_ascii=False)))

    def close(self) -> None:
        if self.keepalive is not None:
            self.keepalive.close()

    def login(self, name: str, password: str) -> str:
        user = USERS.get(name)
        expected = (user[1] if user else "unavailable-demo-account").encode()
        if not hmac.compare_digest(expected, password.encode()) or not user:
            raise StudioError(401, "invalid_login")
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with self.connection() as db:
            db.execute("DELETE FROM session WHERE expires <= ?", (now,))
            db.execute("INSERT INTO session VALUES (?, ?, ?)", (self._digest(token), name, now + SESSION_SECONDS))
        return token

    def user(self, token: str | None) -> str:
        if not token or len(token) != 43:
            raise StudioError(401, "login_required")
        with self.connection() as db:
            row = db.execute(
                "SELECT user FROM session WHERE token = ? AND expires > ?", (self._digest(token), int(time.time()))
            ).fetchone()
        if row is None or row["user"] not in USERS:
            raise StudioError(401, "login_required")
        return row["user"]

    def logout(self, token: str | None) -> None:
        if token and len(token) == 43:
            with self.connection() as db:
                db.execute("DELETE FROM session WHERE token = ?", (self._digest(token),))

    def profile(self, user: str) -> dict:
        name, _, room, role = USERS[user]
        return {"id": user, "name": name, "room": room, "room_name": ROOMS[room], "role": role}

    def snapshot(self, user: str, room: str, after: int = -1) -> dict:
        role = self._role(user, room)
        with self.connection() as db:
            state = self._state(db, room)
        return self._visible(state, role, after)

    def change(self, user: str, room: str, request: dict) -> dict:
        role = self._role(user, room)
        action = request["action"]
        fingerprint = self._digest(json.dumps(request, sort_keys=True, ensure_ascii=False))
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            state = self._state(db, room)
            old = db.execute(
                "SELECT fingerprint, version FROM receipt WHERE room = ? AND user = ? AND id = ?",
                (room, user, request["request_id"]),
            ).fetchone()
            if old:
                if old["fingerprint"] != fingerprint:
                    raise StudioError(409, "idempotency_conflict")
                return {"version": old["version"], "state": self._visible(state, role)}

            version = state["version"] + 1
            target = self._apply(state, user, role, action, version)
            event = {
                "version": version, "action": action["type"], "target": target,
                "actor": USERS[user][0], "client": request["client_id"],
            }
            state["version"] = version
            state["events"] = (state["events"] + [event])[-EVENT_LIMIT:]
            db.execute("UPDATE room SET state = ? WHERE id = ?", (json.dumps(state, ensure_ascii=False), room))
            db.execute("INSERT INTO receipt VALUES (?, ?, ?, ?, ?)", (room, user, request["request_id"], fingerprint, version))
            db.execute("DELETE FROM receipt WHERE room = ? AND version <= ?", (room, version - RETRY_HISTORY))
        return {"version": version, "state": self._visible(state, role)}

    @staticmethod
    def _digest(text: str) -> str:
        return sha256(text.encode()).hexdigest()

    @staticmethod
    def _role(user: str, room: str) -> str:
        _, _, member_room, role = USERS[user]
        if member_room != room:
            raise StudioError(403, "room_forbidden")
        return role

    @staticmethod
    def _state(db, room: str) -> dict:
        return json.loads(db.execute("SELECT state FROM room WHERE id = ?", (room,)).fetchone()["state"])

    @staticmethod
    def _visible(state: dict, role: str, after: int = -1) -> dict:
        flags = ENTITLEMENTS[state["plan"]]
        events = [
            event for event in state["events"] if event["version"] > after
            and ("board" in flags or event["action"] not in ("add_shape", "remove_shape"))
        ]
        board = state["board"] if "board" in flags else None
        return {**state, "board": board, "events": events, "flags": flags, "can_manage_plan": role == "owner"}

    def _apply(self, state: dict, user: str, role: str, action: dict, version: int) -> str | None:
        kind = action["type"]
        if kind == "set_plan":
            if role != "owner":
                raise StudioError(403, "plan_forbidden")
            self._match(state["plan_version"], action["base_plan"], "plan_changed")
            state.update(plan=action["plan"], plan_version=version)
            return None
        if kind in ("add_shape", "remove_shape"):
            return self._apply_board(state, user, action)
        return self._apply_blocks(state, action, version)

    def _apply_blocks(self, state: dict, action: dict, version: int) -> str:
        kind = action["type"]
        block_id = action["block_id"]
        blocks = state["blocks"]
        if kind == "add_block":
            if any(item["id"] == block_id for item in blocks):
                raise StudioError(409, "duplicate_block")
            if len(blocks) >= 40:
                raise StudioError(409, "block_limit")
            blocks.append({"id": block_id, "format": action["format"], "text": action["text"], "revision": version})
            state["order_version"] = version
            return block_id

        block = self._find(blocks, block_id, "block_removed")
        if kind == "move_block":
            self._match(state["order_version"], action["base_order"], "order_changed")
            anchor = action["before_id"]
            if anchor == block_id:
                raise StudioError(422, "invalid_action")
            before = self._find(blocks, anchor, "order_changed") if anchor else None
            blocks.remove(block)
            blocks.insert(blocks.index(before) if before else len(blocks), block)
            state["order_version"] = version
            return block_id

        self._match(block["revision"], action["base_revision"], "block_changed")
        if kind == "remove_block":
            blocks.remove(block)
            state["order_version"] = version
        else:
            block.update(format=action["format"], text=action["text"], revision=version)
        return block_id

    def _apply_board(self, state: dict, user: str, action: dict) -> str:
        if "board" not in ENTITLEMENTS[state["plan"]]:
            raise StudioError(403, "premium_required")
        board = state["board"]
        shape_id = action["shape_id"]
        if action["type"] == "add_shape":
            if any(item["id"] == shape_id for item in board):
                raise StudioError(409, "duplicate_shape")
            if len(board) >= 140:
                raise StudioError(409, "board_limit")
            if action["tool"] != "pen" and len(action["points"]) != 2:
                raise StudioError(422, "invalid_action")
            board.append({"id": shape_id, "user": user, "tool": action["tool"], "color": action["color"], "points": action["points"]})
        else:
            shape = self._find(board, shape_id, "shape_removed")
            if shape["user"] != user:
                raise StudioError(403, "shape_forbidden")
            board.remove(shape)
        return shape_id

    @staticmethod
    def _match(current: int, expected: int, conflict: str) -> None:
        if current != expected:
            raise StudioError(409, conflict)

    @staticmethod
    def _find(items: list, item_id: str, conflict: str) -> dict:
        item = next((item for item in items if item["id"] == item_id), None)
        if item is None:
            raise StudioError(409, conflict)
        return item
