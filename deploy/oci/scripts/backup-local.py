#!/usr/bin/env python3
"""Create a protected local database and media backup."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

from postgres_connection import _connection, _run


BACKUP_DIR = Path('/var/backups/gofer')


def _checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _write_checksum(path: Path) -> None:
    checksum_path = Path(f'{path}.sha256')
    checksum_path.write_text(
        f'{_checksum(path)}  {path.name}\n',
        encoding='ascii',
    )
    os.chmod(checksum_path, 0o600)


def main() -> None:
    os.umask(0o077)
    database_url = os.environ.get('DATABASE_URL', '')
    if not database_url:
        raise ValueError('DATABASE_URL must be set by the protected service environment.')
    media_root = Path(os.environ.get('MEDIA_ROOT', '/var/lib/gofer/media'))
    if not media_root.is_dir():
        raise FileNotFoundError('Configured MEDIA_ROOT does not exist; backup stopped.')

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(BACKUP_DIR, 0o700)
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    database_backup = BACKUP_DIR / f'gofer-db-{timestamp}.dump'
    media_backup = BACKUP_DIR / f'gofer-media-{timestamp}.tar.gz'
    connection_args, connection_env, pass_file = _connection(
        database_url,
        'DATABASE_URL',
    )
    try:
        with database_backup.open('xb'):
            _run([
                'pg_dump',
                *connection_args,
                '--format=custom',
                '--no-owner',
                '--no-acl',
                '--file', str(database_backup),
            ], connection_env)
        _run(['pg_restore', '--list', str(database_backup)], connection_env)
        _write_checksum(database_backup)

        tar_result = subprocess.run(
            [
                'tar',
                '-czf',
                str(media_backup),
                '-C',
                str(media_root.parent),
                media_root.name,
            ],
            check=False,
            env=connection_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        if tar_result.returncode:
            raise RuntimeError(
                f'tar failed with exit code {tar_result.returncode}; '
                'the media backup may be incomplete.'
            )
        subprocess.run(
            ['gzip', '-t', str(media_backup)],
            check=True,
            env=connection_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        _write_checksum(media_backup)
    finally:
        pass_file.unlink(missing_ok=True)

    cutoff = datetime.now(timezone.utc).timestamp() - 14 * 24 * 60 * 60
    patterns = (
        'gofer-db-*.dump',
        'gofer-db-*.dump.sha256',
        'gofer-media-*.tar.gz',
        'gofer-media-*.tar.gz.sha256',
    )
    for pattern in patterns:
        for path in BACKUP_DIR.glob(pattern):
            if path.is_file() and path.stat().st_mtime < cutoff:
                path.unlink()

    print('Database and media backup archives verified.')
    print(f'Backup directory: {BACKUP_DIR}')


if __name__ == '__main__':
    main()
