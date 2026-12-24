# Gofer Scholar Production Database Backup and Recovery

This runbook covers a read-only backup of the existing Render PostgreSQL
database and a restore into a **new, separate, empty** PostgreSQL database.
It does not authorize a production migration, database replacement, or traffic
change.

## Safety gates

1. Do not paste a database URL, password, backup, or student data into chat.
2. Do not save an unencrypted dump to this PC. Verify full-disk encryption
   first, and use a folder that is not synchronized to a public/cloud folder.
   If encryption cannot be confirmed, stop and use an approved encrypted
   machine or volume.
3. Use the Render database's **external** connection details only for the
   source backup. Never put the full URL in a command, script, log, or shell
   history.
4. Restore only to a newly created, uniquely named, empty test database.
   Never restore to the Render database.
5. Do not run `backend/scripts/restore_database.sh`: it uses `--clean` and can
   drop existing objects. Do not use old instructions that restore SQL into
   `$DATABASE_URL`.
6. Keep the Render database and service unchanged. A successful test restore
   is not approval to migrate or cut over.

## What a database dump does and does not contain

A whole-database `pg_dump` in custom format includes database schema and
records, including tables, foreign-key constraints, indexes, sequences,
views, functions, triggers, and large objects. See the
[PostgreSQL `pg_dump` documentation](https://www.postgresql.org/docs/current/app-pgdump.html).

The project's backup commands use `--no-owner --no-acl`. This is intentional
for restore portability, but means database roles, ownership, and grants must
be created separately on a recovery server. A dump does not contain PostgreSQL
server configuration or provider secrets. PostgreSQL extensions may be
referenced by the archive, but the target server must have compatible
extensions installed.

The dump does **not** contain uploaded document bytes. The `Document` rows
store file references; the actual files live in the configured storage
backend. The Render Blueprint comments describe `LOCAL` storage on ephemeral
disk, while the actual `STORAGE_BACKEND` value and any external bucket are
unknown without checking the Render service. Back up files separately from
their actual storage provider and verify that every restored file reference
resolves. Keep student documents private; do not make a bucket or media folder
public.

## 1. Confirm the source and protect the destination

In the Render dashboard, open the existing PostgreSQL database and confirm its
identity, status, PostgreSQL major version, current size, and expiry/backup
options. Use its external connection information privately. Do not assume a
dashboard snapshot exists or is included in the current plan.

On the Windows computer, confirm BitLocker or equivalent full-disk encryption
is enabled on the destination volume. For example, in an elevated PowerShell
window:

```powershell
Get-BitLockerVolume -MountPoint 'C:' |
  Select-Object MountPoint, VolumeStatus, ProtectionStatus
```

If that command is unavailable or access is denied, encryption is **not
verified**; do not store a production dump on that volume. Choose a confirmed
encrypted, non-synchronized destination instead.

Use PostgreSQL client tools at the same major version as, or newer than, the
Render server. The local tools must also be able to connect using TLS. The
following example assumes PostgreSQL 18 is installed; change `$PgBin` if
needed:

```powershell
$PgBin = 'C:\Program Files\PostgreSQL\18\bin'
& "$PgBin\pg_dump.exe" --version
```

Create a restricted folder on the confirmed encrypted volume:

```powershell
$BackupDir = 'C:\GoferSecureBackups'
New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null
$CurrentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$Grant = '{0}:(OI)(CI)F' -f $CurrentUser
& icacls.exe $BackupDir /inheritance:r /grant:r $Grant
```

Check the `icacls` result before proceeding. The folder should not inherit
access for unrelated accounts. Folder permissions do not replace disk
encryption.

## 2. Create and verify a production backup

From the Render external connection details, enter the host, port, username,
and database name at the prompts below. Do not paste the whole URL into a
command. `pg_dump` will prompt separately for the password without echoing it.

```powershell
$SourceHost = Read-Host 'Render external database host'
$SourcePort = Read-Host 'Render external database port'
$SourceUser = Read-Host 'Render database username'
$SourceDb = Read-Host 'Render database name'
$env:PGSSLMODE = 'require'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$DumpFile = Join-Path $BackupDir "gofer-production-$Stamp.dump"

& "$PgBin\pg_dump.exe" `
  --host $SourceHost `
  --port $SourcePort `
  --username $SourceUser `
  --dbname $SourceDb `
  --format=custom `
  --no-owner `
  --no-acl `
  --file $DumpFile `
  --password

if ($LASTEXITCODE -ne 0) {
  throw 'pg_dump failed. Keep the Render database unchanged and resolve the error before continuing.'
}
```

Validate the archive structure and record a SHA-256 checksum:

```powershell
& "$PgBin\pg_restore.exe" --list $DumpFile *> $null
if ($LASTEXITCODE -ne 0) {
  throw 'pg_restore could not read the archive; do not treat it as a valid backup.'
}

$Hash = (Get-FileHash -LiteralPath $DumpFile -Algorithm SHA256).Hash
"$Hash  $(Split-Path -Leaf $DumpFile)" |
  Set-Content -LiteralPath "$DumpFile.sha256" -Encoding ascii
Write-Output 'Archive listing and SHA-256 creation passed.'
```

`pg_restore --list` checks that the archive directory can be read; it is **not**
a substitute for a full restore test. Keep both files together and protected.
If copying them to another encrypted location, recompute the hash there and
compare it before restoring.

## 3. Restore into a separate empty database

Use pgAdmin or `createdb` with a local PostgreSQL account that is authorized to
create a database. Choose a new name, such as
`gofer_restore_test_YYYYMMDD_HHMMSS`. If the name already exists, choose a
different name; do not drop or reuse an existing database.

Example using PostgreSQL command-line tools (the local account password is
prompted, not placed in the command):

```powershell
$TargetDb = Read-Host 'New empty local restore database name'
$TargetUser = Read-Host 'Local PostgreSQL restore role'
& "$PgBin\createdb.exe" `
  --host localhost `
  --port 5432 `
  --username $TargetUser `
  --owner $TargetUser `
  --maintenance-db postgres `
  --password `
  $TargetDb

if ($LASTEXITCODE -ne 0) {
  throw 'Could not create the new target database. Do not substitute an existing database.'
}

& "$PgBin\pg_restore.exe" `
  --host localhost `
  --port 5432 `
  --username $TargetUser `
  --dbname $TargetDb `
  --exit-on-error `
  --single-transaction `
  --no-owner `
  --no-acl `
  --password `
  $DumpFile

if ($LASTEXITCODE -ne 0) {
  throw 'Restore failed. Keep the Render source unchanged; investigate only the new test database.'
}
```

Do not add `--clean`, `--if-exists`, or `--create`. The target must be empty
before restore. A successful restore command verifies that PostgreSQL could
recreate and load the archived objects; extension availability or major
version differences can still cause a restore to fail.

## 4. Verify the restored database

Compare source and restored counts without selecting or displaying student
records. Run the same queries against the Render source (read-only) and the
new local target, and compare the results:

```sql
SELECT COUNT(*) AS applied_migrations FROM django_migrations;
SELECT COUNT(*) AS users FROM accounts_user;
SELECT COUNT(*) AS applications FROM applications_application;
SELECT COUNT(*) AS documents FROM documents;
SELECT COUNT(*) AS scholarships FROM scholarships_scholarship;
SELECT COUNT(*) AS opportunities FROM opportunities_opportunity;
SELECT COUNT(*) AS validated_foreign_keys
FROM pg_constraint
WHERE contype = 'f' AND convalidated;
```

Use `psql -X --password` with host, port, username, and database supplied as
separate options; it prompts for the password. Do not run `migrate` during
verification. For reliable source/target row-count comparisons, pause
application writes briefly so counts taken at different times do not diverge.
Keep the source database intact regardless of the result.

The existing
[`deploy/oci/scripts/restore-and-verify.py`](./oci/scripts/restore-and-verify.py)
automates a Linux source-to-empty-target restore and compares Django migration
records, table names, and per-table row counts. It writes under
`/var/backups/gofer/migration`, is not a Windows runbook, does not back up
media, and does not compare every constraint, sequence value, or extension
version. Do not assume its unit tests are a production restore test.

## Existing project scripts: important limitations

- [`deploy/oci/scripts/backup-local.py`](./oci/scripts/backup-local.py) backs
  up the database URL and a local `MEDIA_ROOT` tarball. It is for the OCI
  server's persistent paths, not proof that Render media was backed up. It
  also automatically removes matching backups older than 14 days.
- [`deploy/oci/scripts/restore-and-verify.py`](./oci/scripts/restore-and-verify.py)
  creates a database dump and restores it to a separate empty target; it does
  not migrate or replace the source.
- [`backend/scripts/backup_database.ps1`](../backend/scripts/backup_database.ps1)
  is configured for a local development database, not the Render source.
- [`backend/scripts/backup_database.sh`](../backend/scripts/backup_database.sh)
  accepts `DATABASE_URL` as a command argument to `pg_dump`; do not use it for
  a credential-sensitive production backup.
- [`backend/scripts/restore_database.sh`](../backend/scripts/restore_database.sh)
  restores with `--clean --if-exists`, which can drop target objects. Do not
  use it for a safety rehearsal.

## Recovery rule

If the backup or restore fails, stop. Do not change the Render database URL,
run migrations, restore into Render, or change traffic. Preserve the original
database and escalate with the sanitized error (never the URL, password, or
student data). A production migration or cutover requires a separately
verified backup, a successful restore test, a reviewed production migration
plan, and explicit release approval.
