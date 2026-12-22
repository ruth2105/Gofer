"""PostgreSQL URL handling that keeps credentials out of process arguments."""

import os
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit


def _pgpass_escape(value: str) -> str:
    return value.replace('\\', '\\\\').replace(':', '\\:')


def _identity(raw_url: str, label: str) -> tuple[str, int, str, str]:
    parsed = urlsplit(raw_url)
    if parsed.scheme not in ('postgres', 'postgresql'):
        raise ValueError(f'{label} must be a PostgreSQL URL.')
    host = parsed.hostname
    username = unquote(parsed.username or '')
    database = unquote(parsed.path.lstrip('/'))
    if not host or not username or not database:
        raise ValueError(f'{label} must include host, username, and database.')
    if ',' in host:
        raise ValueError(f'{label} must use a single PostgreSQL host.')
    return host, parsed.port or 5432, username, database


def _connection(raw_url: str, label: str) -> tuple[list[str], dict[str, str], Path]:
    identity = _identity(raw_url, label)
    host, port, username, database = identity
    parsed = urlsplit(raw_url)
    password = unquote(parsed.password or '')
    if not password:
        raise ValueError(f'{label} must include a password.')

    connection_args = [
        '--host', host,
        '--port', str(port),
        '--username', username,
        '--dbname', database,
        '--no-password',
    ]

    pass_file = tempfile.NamedTemporaryFile(
        mode='w',
        encoding='utf-8',
        prefix='gofer-pgpass-',
        delete=False,
    )
    try:
        pass_file.write(':'.join((
            _pgpass_escape(host),
            str(port),
            _pgpass_escape(database),
            _pgpass_escape(username),
            _pgpass_escape(password),
        )))
        pass_file.write('\n')
    finally:
        pass_file.close()
    os.chmod(pass_file.name, 0o600)

    env = os.environ.copy()
    for key in (
        'DATABASE_URL',
        'SOURCE_DATABASE_URL',
        'TARGET_DATABASE_URL',
        'PGPASSWORD',
        'PGPASSFILE',
        'PGSERVICE',
        'PGSERVICEFILE',
    ):
        env.pop(key, None)
    env['PGPASSFILE'] = pass_file.name
    query = parse_qs(parsed.query, keep_blank_values=False)
    env['PGSSLMODE'] = query.get('sslmode', ['require'])[0]
    query_env = {
        'sslrootcert': 'PGSSLROOTCERT',
        'sslcert': 'PGSSLCERT',
        'sslkey': 'PGSSLKEY',
        'connect_timeout': 'PGCONNECT_TIMEOUT',
        'application_name': 'PGAPPNAME',
        'target_session_attrs': 'PGTARGETSESSIONATTRS',
    }
    for key, env_key in query_env.items():
        if key in query:
            env[env_key] = query[key][0]

    return connection_args, env, Path(pass_file.name)


def _run(args: list[str], env: dict[str, str]) -> str:
    result = subprocess.run(
        args,
        env=env,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(
            f'{Path(args[0]).name} failed with exit code {result.returncode}: '
            f'{(result.stderr or "").strip()}'
        )
    return result.stdout.strip()
