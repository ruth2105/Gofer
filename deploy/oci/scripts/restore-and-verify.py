#!/usr/bin/env python3
"""Back up Render PostgreSQL, restore only into an empty target, and verify."""

from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path

from postgres_connection import _connection, _identity, _run


BACKUP_DIR = Path('/var/backups/gofer/migration')


def _query(connection_args: list[str], env: dict[str, str], sql: str) -> str:
    return _run([
        'psql',
        '-X',
        '-A',
        '-t',
        '-F', '\t',
        *connection_args,
        '-c', sql,
    ], env)


def _tables(connection_args: list[str], env: dict[str, str]) -> list[tuple[str, str]]:
    result = _query(
        connection_args,
        env,
        """
        SELECT schemaname, tablename
        FROM pg_tables
        WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
        ORDER BY schemaname, tablename
        """,
    )
    if not result:
        return []
    return [tuple(line.split('\t', 1)) for line in result.splitlines()]


def _table_counts(
    connection_args: list[str],
    env: dict[str, str],
    tables: list[tuple[str, str]],
) -> dict[tuple[str, str], str]:
    counts = {}
    for schema, table in tables:
        quoted_schema = schema.replace('"', '""')
        quoted_table = table.replace('"', '""')
        relation = f'"{quoted_schema}"."{quoted_table}"'
        counts[(schema, table)] = _query(
            connection_args,
            env,
            f'SELECT COUNT(*) FROM {relation}',
        )
    return counts


def _migration_state(connection_args: list[str], env: dict[str, str]) -> list[str]:
    present = _query(
        connection_args,
        env,
        "SELECT to_regclass('public.django_migrations') IS NOT NULL",
    )
    if present != 't':
        raise RuntimeError('The database has no public django_migrations table.')
    result = _query(
        connection_args,
        env,
        'SELECT app || chr(9) || name '
        'FROM public.django_migrations ORDER BY app, name',
    )
    return result.splitlines()


def main() -> None:
    os.umask(0o077)
    source_url = os.environ.get('SOURCE_DATABASE_URL', '')
    target_url = os.environ.get('TARGET_DATABASE_URL', '')
    if not source_url or not target_url:
        raise ValueError(
            'Set SOURCE_DATABASE_URL and TARGET_DATABASE_URL in the protected environment.'
        )
    if _identity(source_url, 'SOURCE_DATABASE_URL') == _identity(
        target_url,
        'TARGET_DATABASE_URL',
    ):
        raise ValueError('Source and target must be different databases.')

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(BACKUP_DIR, 0o700)
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup_path = BACKUP_DIR / f'render-production-{timestamp}.dump'
    checksum_path = Path(f'{backup_path}.sha256')
    source_pass = None
    target_pass = None
    try:
        source_args, source_env, source_pass = _connection(
            source_url,
            'SOURCE_DATABASE_URL',
        )
        target_args, target_env, target_pass = _connection(
            target_url,
            'TARGET_DATABASE_URL',
        )
        with backup_path.open('xb'):
            _run([
                'pg_dump',
                *source_args,
                '--format=custom',
                '--no-owner',
                '--no-acl',
                '--file', str(backup_path),
            ], source_env)

        _run(['pg_restore', '--list', str(backup_path)], source_env)
        digest_hasher = hashlib.sha256()
        with backup_path.open('rb') as backup_file:
            for block in iter(lambda: backup_file.read(1024 * 1024), b''):
                digest_hasher.update(block)
        digest = digest_hasher.hexdigest()
        checksum_path.write_text(
            f'{digest}  {backup_path.name}\n',
            encoding='ascii',
        )
        os.chmod(backup_path, 0o600)
        os.chmod(checksum_path, 0o600)

        target_objects = _query(
            target_args,
            target_env,
            """
            SELECT COUNT(*)
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
              AND n.nspname NOT LIKE 'pg_toast%'
              AND c.relkind IN ('r', 'p', 'v', 'm', 'S', 'f')
            """,
        )
        target_schemas = _query(
            target_args,
            target_env,
            """
            SELECT COUNT(*)
            FROM pg_namespace
            WHERE nspname NOT IN ('pg_catalog', 'information_schema', 'public')
              AND nspname NOT LIKE 'pg_toast%'
            """,
        )
        if target_objects != '0' or target_schemas != '0':
            raise RuntimeError(
                'Target database is not empty; restore was refused. '
                'Use a newly-created empty database.'
            )

        source_migrations = _migration_state(source_args, source_env)
        _run([
            'pg_restore',
            '--exit-on-error',
            '--single-transaction',
            '--no-owner',
            '--no-acl',
            *target_args,
            str(backup_path),
        ], target_env)

        restored_migrations = _migration_state(target_args, target_env)
        if source_migrations != restored_migrations:
            raise RuntimeError(
                'Source and restored Django migration records differ.'
            )

        source_tables = _tables(source_args, source_env)
        restored_tables = _tables(target_args, target_env)
        if source_tables != restored_tables:
            raise RuntimeError('Source and restored table lists differ.')
        if _table_counts(source_args, source_env, source_tables) != _table_counts(
            target_args,
            target_env,
            restored_tables,
        ):
            raise RuntimeError(
                'Source and restored table row counts differ; keep the source intact.'
            )
    finally:
        if source_pass is not None:
            source_pass.unlink(missing_ok=True)
        if target_pass is not None:
            target_pass.unlink(missing_ok=True)

    print('Backup archive, migration state, table list, and row counts verified.')
    print(f'Protected backup: {backup_path}')
    print(f'Checksum file: {checksum_path}')


if __name__ == '__main__':
    main()
