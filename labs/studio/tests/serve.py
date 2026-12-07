import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server.app import create_app


with TemporaryDirectory() as directory:
    port = int(os.environ.get("STUDIO_TEST_PORT") or 18101)
    app = create_app(Path(directory) / "browser-test.sqlite3", port=port)
    uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False)
