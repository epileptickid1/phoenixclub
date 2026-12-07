import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock

from sqlalchemy.exc import SQLAlchemyError

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
from app import uploads


def test_cleanup_only_unlinks_unreferenced_generated_uploads(tmp_path, monkeypatch):
    directory = tmp_path / 'uploads'
    directory.mkdir()
    monkeypatch.setattr(uploads, 'UPLOAD_DIR', directory)
    created = []
    shared = uploads.write_upload(b'image still in the catalog', '.png', created)
    discarded = uploads.write_upload(b'image written before a rollback', '.png', created)
    shared_path = directory / Path(shared).name
    discarded_path = directory / Path(discarded).name
    outside_directory = tmp_path / discarded_path.name
    outside_directory.write_bytes(b'keep')
    legacy = directory / 'legacy.png'
    legacy.write_bytes(b'keep')

    db = AsyncMock()
    db.scalars.side_effect = SQLAlchemyError('commit status unavailable')
    asyncio.run(uploads.remove_unreferenced_uploads(db, created))
    assert discarded_path.is_file() and shared_path.is_file()

    db.scalars.side_effect = None
    db.scalars.return_value = [shared]
    asyncio.run(uploads.remove_unreferenced_uploads(db, created + [
        f'/static/uploads/../{outside_directory.name}', '/static/uploads/legacy.png',
        f'https://example.com{shared}',
    ]))
    assert not discarded_path.exists()
    assert shared_path.is_file() and outside_directory.is_file() and legacy.is_file()
