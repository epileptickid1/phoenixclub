from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parents[2]
# Containers receive explicit environment variables. Local development uses this
# single file; archived MSSQL settings and test credentials are never auto-loaded.
load_dotenv(PROJECT_DIR / '.envs' / 'app.env')
