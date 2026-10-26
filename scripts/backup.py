"""Copy a database dump and uploaded files without shell/binary redirection issues.

Place the site in maintenance mode and drain writes before running this command.
Copy the resulting backup folder off-host. See docs/maintenance.md for restore steps.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess
from uuid import uuid4

parser = argparse.ArgumentParser()
parser.add_argument('--env-file', default='.envs/app.env')
parser.add_argument('--project', default='phoenixclub')
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
destination = root / 'database' / 'backups' / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:6])
destination.mkdir(parents=True)
compose = ['docker', 'compose', '--env-file', args.env_file, '-p', args.project]
try:
    with (destination / 'database.dump').open('wb') as output:
        subprocess.run(compose + ['exec', '-T', 'postgres', 'sh', '-c',
                                 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc'],
                       cwd=root, stdout=output, check=True)
    with (destination / 'uploads.tar').open('wb') as output:
        subprocess.run(compose + ['run', '--rm', '--no-deps', '-T', 'backend', 'tar', '-C', '/app/backend/app/static/uploads', '-cf', '-', '.'],
                       cwd=root, stdout=output, check=True)
except Exception:
    (destination / 'INCOMPLETE').write_text('Backup failed. Do not use this directory as a complete backup.')
    raise
print(f'Backup saved to {destination}. Copy it off-host and test restoration.')
