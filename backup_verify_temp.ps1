$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$pgBin = 'C:\Program Files\PostgreSQL\18\bin'
$pgDump = Join-Path $pgBin 'pg_dump.exe'
$pgRestore = Join-Path $pgBin 'pg_restore.exe'
$psql = Join-Path $pgBin 'psql.exe'
$createdb = Join-Path $pgBin 'createdb.exe'
$requiredTools = @($pgDump, $pgRestore, $psql, $createdb)
foreach ($tool in $requiredTools) {
    if (-not (Test-Path $tool)) {
        throw 'Required PostgreSQL 18 client tool is missing.'
    }
}

function Read-SecureText {
    param([string]$Prompt)

    $secureValue = Read-Host $Prompt -AsSecureString
    if ($null -eq $secureValue -or $secureValue.Length -eq 0) {
        throw 'Required secure input was empty.'
    }

    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureValue)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
        $secureValue.Dispose()
    }
}

function Invoke-ReadOnlyQuery {
    param([string]$Sql)

    $readOnlySql = "BEGIN TRANSACTION READ ONLY;`n$Sql`nCOMMIT;"
    $result = & $psql --no-password --no-psqlrc --quiet --tuples-only --no-align `
        --field-separator '|' --set ON_ERROR_STOP=1 --command $readOnlySql 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw 'A read-only PostgreSQL query failed.'
    }

    return ,@($result | ForEach-Object { ([string]$_).Trim() } | Where-Object { $_ })
}

$originalPgEnvironment = @{}
$pgVariableNames = @(
    'PGHOST', 'PGPORT', 'PGDATABASE', 'PGUSER', 'PGPASSWORD',
    'PGSSLMODE', 'PGAPPNAME', 'PGCONNECT_TIMEOUT'
)
foreach ($name in $pgVariableNames) {
    $originalPgEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}

$backupDirectory = $null
$reportPath = $null
$step = 'local PostgreSQL preflight'

try {
    $localSettings = @{}
    $localSettingsPath = Join-Path $PSScriptRoot 'backend\.env'
    if (Test-Path -LiteralPath $localSettingsPath) {
        foreach ($line in Get-Content -LiteralPath $localSettingsPath) {
            if ($line -match '^\s*(DB_HOST|DB_PORT|DB_NAME|DB_USER|DB_PASSWORD)\s*=\s*(.*?)\s*$') {
                $value = $matches[2].Trim()
                if (
                    ($value.StartsWith('"') -and $value.EndsWith('"')) -or
                    ($value.StartsWith("'") -and $value.EndsWith("'"))
                ) {
                    $value = $value.Substring(1, $value.Length - 2)
                }
                $localSettings[$matches[1]] = $value
            }
        }
    }

    $localHost = $localSettings['DB_HOST']
    if ([string]::IsNullOrWhiteSpace($localHost)) {
        $localHost = '127.0.0.1'
    }
    if ($localHost -notin @('localhost', '127.0.0.1', '::1')) {
        throw 'Local restore credentials must target loopback, not a remote database.'
    }

    $localPort = $localSettings['DB_PORT']
    if ([string]::IsNullOrWhiteSpace($localPort)) {
        $localPort = '5432'
    }
    $localDatabase = $localSettings['DB_NAME']
    if ([string]::IsNullOrWhiteSpace($localDatabase)) {
        $localDatabase = 'postgres'
    }
    $localUser = $localSettings['DB_USER']
    if ([string]::IsNullOrWhiteSpace($localUser)) {
        $localUser = Read-Host 'Local PostgreSQL admin username'
    }
    if ([string]::IsNullOrWhiteSpace($localUser)) {
        throw 'Local PostgreSQL admin username is required.'
    }
    $localPassword = $localSettings['DB_PASSWORD']
    if ([string]::IsNullOrWhiteSpace($localPassword)) {
        $localPassword = Read-SecureText 'Local PostgreSQL admin password (input hidden)'
    }

    $localHost = '127.0.0.1'
    $env:PGHOST = $localHost
    $env:PGPORT = $localPort
    $env:PGUSER = $localUser
    $env:PGPASSWORD = $localPassword
    $env:PGDATABASE = $localDatabase
    $env:PGSSLMODE = 'prefer'
    $env:PGCONNECT_TIMEOUT = '15'

    $localPreflightSql = @'
SELECT CASE WHEN r.rolcreatedb OR r.rolsuper THEN 'can-create-db' ELSE 'cannot-create-db' END
FROM pg_roles AS r
WHERE r.rolname = current_user;
'@
    $localPreflight = Invoke-ReadOnlyQuery $localPreflightSql
    if ($localPreflight.Count -ne 1) {
        throw 'Could not verify local PostgreSQL role permissions.'
    }

    if ($localPreflight[0] -ne 'can-create-db') {
        Write-Output 'The configured local database role cannot create a temporary database.'
        $adminUser = 'postgres'
        $adminPassword = $localSettings['DB_PASSWORD']
        if ([string]::IsNullOrWhiteSpace($adminPassword)) {
            $adminUser = Read-Host 'Local PostgreSQL administrator username (press Enter for postgres)'
            if ([string]::IsNullOrWhiteSpace($adminUser)) {
                $adminUser = 'postgres'
            }
            $adminPassword = Read-SecureText 'Local PostgreSQL administrator password (input hidden)'
        }

        $localUser = $adminUser
        $localPassword = $adminPassword
        $adminPassword = $null
        $env:PGUSER = $localUser
        $env:PGPASSWORD = $localPassword
        $localPreflight = Invoke-ReadOnlyQuery $localPreflightSql
        if ($localPreflight.Count -ne 1 -or $localPreflight[0] -ne 'can-create-db') {
            throw 'The local PostgreSQL administrator credentials lack database-creation permission.'
        }
    }

    $step = 'protected backup folder setup'
    $timestamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
    $backupRoot = Join-Path $env:LOCALAPPDATA 'GoferExam\production-backups'
    $backupDirectory = Join-Path $backupRoot $timestamp
    New-Item -ItemType Directory -Path $backupDirectory -Force | Out-Null

    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $userRule = '{0}:(OI)(CI)F' -f $identity
    & icacls.exe $backupDirectory /inheritance:r /grant:r $userRule 'SYSTEM:(OI)(CI)F' | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not restrict backup folder permissions.'
    }

    $backupPath = Join-Path $backupDirectory 'gofere-production.dump'
    $reportPath = Join-Path $backupDirectory 'verification-report.txt'

    $step = 'secure Render connection prompt'
    Write-Output 'Paste the Render external PostgreSQL URL at the hidden prompt. It will not be displayed.'
    $sourceUrlText = Read-SecureText 'Render external PostgreSQL URL (input hidden)'
    try {
        $sourceUri = [System.Uri]$sourceUrlText
    }
    catch {
        $sourceUrlText = $null
        throw 'The secure connection input is not a valid PostgreSQL URL.'
    }
    $sourceUrlText = $null

    if (
        $sourceUri.Scheme -notin @('postgres', 'postgresql') -or
        -not $sourceUri.Host.EndsWith('.render.com', [StringComparison]::OrdinalIgnoreCase)
    ) {
        throw 'The connection must use the Render external PostgreSQL endpoint.'
    }

    $encodedCredentials = $sourceUri.UserInfo
    $credentialSeparator = $encodedCredentials.IndexOf(':')
    if ($credentialSeparator -lt 1) {
        throw 'The secure connection input does not contain expected credentials.'
    }

    $databaseName = [Uri]::UnescapeDataString($sourceUri.AbsolutePath.Trim('/'))
    if ($databaseName -ne 'gofere') {
        throw 'The connection does not target the expected gofere database.'
    }

    $env:PGHOST = $sourceUri.DnsSafeHost
    if ($sourceUri.Port -gt 0) {
        $env:PGPORT = [string]$sourceUri.Port
    }
    else {
        $env:PGPORT = '5432'
    }
    $env:PGUSER = [Uri]::UnescapeDataString($encodedCredentials.Substring(0, $credentialSeparator))
    $env:PGPASSWORD = [Uri]::UnescapeDataString($encodedCredentials.Substring($credentialSeparator + 1))
    $env:PGDATABASE = $databaseName
    $env:PGSSLMODE = 'require'
    $env:PGCONNECT_TIMEOUT = '20'
    $env:PGAPPNAME = 'gofer-read-only-backup'
    $encodedCredentials = $null
    $sourceUri = $null

    $step = 'production database identity check'
    $productionIdentity = Invoke-ReadOnlyQuery "SELECT current_database() || '|' || current_setting('server_version_num');"
    if (
        $productionIdentity.Count -ne 1 -or
        $productionIdentity[0] -notmatch '^gofere\|'
    ) {
        throw 'The connection did not resolve to the expected production database.'
    }
    $productionVersion = $productionIdentity[0].Split('|')[1]

    $step = 'production PostgreSQL backup'
    $dumpErrorPath = Join-Path $backupDirectory 'pg-dump-error.txt'
    & $pgDump --no-password --format=custom --blobs --file $backupPath 2>$dumpErrorPath
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $backupPath)) {
        $sanitizedDumpError = @()
        if (Test-Path -LiteralPath $dumpErrorPath) {
            $sanitizedDumpError = Get-Content -LiteralPath $dumpErrorPath -ErrorAction SilentlyContinue |
                ForEach-Object {
                    $line = [string]$_
                    $line = [regex]::Replace(
                        $line,
                        '(?i)(postgres(ql)?://[^\\s]+)',
                        '<render-url-redacted>'
                    )
                    $line = [regex]::Replace(
                        $line,
                        '(?i)(password\\s*[=:]\\s*)[^\\s]+',
                        '$1<redacted>'
                    )
                    $line
                }
        }
        $sanitizedDumpErrorText = ($sanitizedDumpError -join ' ')
        if ($sanitizedDumpErrorText.Length -gt 500) {
            $sanitizedDumpErrorText = $sanitizedDumpErrorText.Substring(0, 500)
        }
        [IO.File]::WriteAllText(
            $reportPath,
            "Backup workflow stopped during: production PostgreSQL backup`r`n" +
            "Sanitized pg_dump error: $sanitizedDumpErrorText`r`n",
            [Text.Encoding]::UTF8
        )
        if ($sanitizedDumpErrorText) {
            Write-Output ("Sanitized pg_dump error: $sanitizedDumpErrorText")
        }
        throw 'pg_dump failed; no verified backup was produced.'
    }

    $step = 'backup archive validation'
    $archiveContents = & $pgRestore --list $backupPath 2>$null
    if ($LASTEXITCODE -ne 0 -or $archiveContents.Count -eq 0) {
        throw 'pg_restore could not read the backup archive.'
    }
    $archivePublicTableCount = [regex]::Matches(
        ($archiveContents -join "`n"),
        '(?m)^\d+;\s+\d+\s+\d+\s+TABLE\s+public\s+'
    ).Count
    if ($archivePublicTableCount -eq 0) {
        throw 'The backup archive contains no public tables.'
    }
    $archiveContents = $null

    $step = 'temporary local database creation'
    $restoreDatabase = 'gofere_verify_{0}' -f (Get-Date).ToUniversalTime().ToString('yyyyMMddHHmmss')
    $env:PGHOST = 'localhost'
    $env:PGPORT = '5432'
    $env:PGUSER = $localUser
    $env:PGPASSWORD = $localPassword
    $env:PGDATABASE = $localDatabase
    $env:PGSSLMODE = 'prefer'
    $env:PGAPPNAME = 'gofer-backup-restore-verification'
    $existingDatabase = Invoke-ReadOnlyQuery (
        "SELECT 'exists' FROM pg_database WHERE datname = '{0}';" -f $restoreDatabase
    )
    if ($existingDatabase.Count -gt 0) {
        throw 'The generated local restore database name already exists.'
    }
    & $createdb --no-password --host=127.0.0.1 "--port=$localPort" --username $localUser `
        "--maintenance-db=$localDatabase" $restoreDatabase 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not create the separate local restore database.'
    }

    $step = 'backup restore validation'
    & $pgRestore --no-password --exit-on-error --single-transaction --no-owner --no-acl `
        --host=127.0.0.1 "--port=$localPort" --username $localUser `
        --dbname $restoreDatabase $backupPath 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw 'The full restore into the separate local database failed.'
    }

    $localTableCountSql = @'
SELECT COUNT(*)
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_type = 'BASE TABLE';
'@
    $restoredTableCount = [int](Invoke-ReadOnlyQuery $localTableCountSql)[0]
    if ($restoredTableCount -ne $archivePublicTableCount) {
        throw 'The restored public table count does not match the backup archive.'
    }

    $migrationSql = @'
SELECT app || '|' || name
FROM django_migrations
WHERE app IN ('accounts', 'opportunities', 'scholarships', 'students')
ORDER BY app, name;
'@
    $scholarshipSummarySql = @'
WITH source_rows AS (
    SELECT
        r.scholarship_id,
        CASE WHEN
            r.verification_status = 'VERIFIED'
            AND r.source_status = 'AVAILABLE'
            AND r.verified_at IS NOT NULL
            AND verifier.role IN ('ADMIN', 'SUPERADMIN')
            AND source.is_active IS TRUE
        THEN 1 ELSE 0 END AS deployed_valid,
        CASE WHEN
            r.verification_status = 'VERIFIED'
            AND r.source_status = 'AVAILABLE'
            AND r.verified_at IS NOT NULL
            AND verifier.role IN ('ADMIN', 'SUPERADMIN')
            AND source.is_active IS TRUE
            AND r.normalized_deadline = scholarship.application_deadline
            AND r.normalized_deadline >= CURRENT_DATE
            AND (
                (
                    scholarship.application_url <> ''
                    AND r.official_application_url = scholarship.application_url
                )
                OR (
                    scholarship.application_url = ''
                    AND scholarship.website_url <> ''
                    AND r.official_source_url = scholarship.website_url
                )
            )
        THEN 1 ELSE 0 END AS latest_valid
    FROM opportunities_opportunitysourcerecord AS r
    JOIN scholarships_scholarship AS scholarship
      ON scholarship.id = r.scholarship_id
    JOIN opportunities_opportunitysource AS source
      ON source.id = r.source_id
    LEFT JOIN accounts_user AS verifier
      ON verifier.id = r.verified_by_id
    WHERE r.scholarship_id IS NOT NULL
),
source_aggregate AS (
    SELECT
        scholarship_id,
        COUNT(*) AS record_count,
        COUNT(*) FILTER (WHERE deployed_valid = 1) AS deployed_valid_count,
        COUNT(*) FILTER (WHERE deployed_valid = 0) AS deployed_invalid_count,
        COUNT(*) FILTER (WHERE latest_valid = 1) AS latest_valid_count,
        COUNT(*) FILTER (WHERE latest_valid = 0) AS latest_invalid_count
    FROM source_rows
    GROUP BY scholarship_id
),
scholarship_facts AS (
    SELECT
        scholarship.id,
        scholarship.is_published,
        scholarship.status,
        scholarship.application_deadline,
        COALESCE(source_aggregate.record_count, 0) AS record_count,
        COALESCE(source_aggregate.deployed_valid_count, 0) AS deployed_valid_count,
        COALESCE(source_aggregate.deployed_invalid_count, 0) AS deployed_invalid_count,
        COALESCE(source_aggregate.latest_valid_count, 0) AS latest_valid_count,
        COALESCE(source_aggregate.latest_invalid_count, 0) AS latest_invalid_count
    FROM scholarships_scholarship AS scholarship
    LEFT JOIN source_aggregate
      ON source_aggregate.scholarship_id = scholarship.id
),
metrics AS (
    SELECT 'database_date' AS metric, CURRENT_DATE::text AS value
    UNION ALL SELECT 'scholarships.total', COUNT(*)::text FROM scholarship_facts
    UNION ALL SELECT 'scholarships.published',
        COUNT(*)::text FROM scholarship_facts WHERE is_published
    UNION ALL SELECT 'scholarships.unpublished',
        COUNT(*)::text FROM scholarship_facts WHERE NOT is_published
    UNION ALL SELECT 'scholarships.status_open',
        COUNT(*)::text FROM scholarship_facts WHERE status = 'OPEN'
    UNION ALL SELECT 'scholarships.status_upcoming',
        COUNT(*)::text FROM scholarship_facts WHERE status = 'UPCOMING'
    UNION ALL SELECT 'scholarships.status_closed',
        COUNT(*)::text FROM scholarship_facts WHERE status = 'CLOSED'
    UNION ALL SELECT 'scholarships.status_expired',
        COUNT(*)::text FROM scholarship_facts WHERE status = 'EXPIRED'
    UNION ALL SELECT 'deadlines.expired',
        COUNT(*)::text FROM scholarship_facts WHERE application_deadline < CURRENT_DATE
    UNION ALL SELECT 'deadlines.today',
        COUNT(*)::text FROM scholarship_facts WHERE application_deadline = CURRENT_DATE
    UNION ALL SELECT 'deadlines.future',
        COUNT(*)::text FROM scholarship_facts WHERE application_deadline > CURRENT_DATE
    UNION ALL SELECT 'published.deadline_expired',
        COUNT(*)::text FROM scholarship_facts
        WHERE is_published AND application_deadline < CURRENT_DATE
    UNION ALL SELECT 'published.deadline_unexpired',
        COUNT(*)::text FROM scholarship_facts
        WHERE is_published AND application_deadline >= CURRENT_DATE
    UNION ALL SELECT 'published.with_no_source_records',
        COUNT(*)::text FROM scholarship_facts
        WHERE is_published AND record_count = 0
    UNION ALL SELECT 'published.with_invalid_deployed_source',
        COUNT(*)::text FROM scholarship_facts
        WHERE is_published AND deployed_invalid_count > 0
    UNION ALL SELECT 'published.visible_by_deployed_filter',
        COUNT(*)::text FROM scholarship_facts
        WHERE is_published AND deployed_invalid_count = 0
    UNION ALL SELECT 'published.current_with_no_valid_latest_source',
        COUNT(*)::text FROM scholarship_facts
        WHERE is_published AND application_deadline >= CURRENT_DATE
          AND latest_valid_count = 0
    UNION ALL SELECT 'published.current_with_mixed_latest_sources',
        COUNT(*)::text FROM scholarship_facts
        WHERE is_published AND application_deadline >= CURRENT_DATE
          AND latest_valid_count > 0 AND latest_invalid_count > 0
    UNION ALL SELECT 'published.visible_by_latest_filter',
        COUNT(*)::text FROM scholarship_facts
        WHERE is_published AND application_deadline >= CURRENT_DATE
          AND latest_valid_count > 0 AND latest_invalid_count = 0
)
SELECT metric || '|' || value
FROM metrics
ORDER BY metric;
'@
    $sourceStatusSql = @'
SELECT
    'sources|' || r.verification_status || '|' || r.source_status || '|'
    || COUNT(*)::text || '|' || COUNT(DISTINCT r.scholarship_id)::text
FROM opportunities_opportunitysourcerecord AS r
JOIN scholarships_scholarship AS scholarship
  ON scholarship.id = r.scholarship_id
WHERE scholarship.is_published
GROUP BY r.verification_status, r.source_status
ORDER BY r.verification_status, r.source_status;
'@
    $schemaCheckSql = @'
WITH expected(table_name, column_name) AS (
    VALUES
        ('accounts_securityauditevent', 'action'),
        ('accounts_securityauditevent', 'actor_id'),
        ('accounts_securityauditevent', 'target_id'),
        ('opportunities_opportunity', 'documents_required'),
        ('opportunities_opportunity', 'eligibility_notes'),
        ('opportunities_opportunity', 'eligibility_scope'),
        ('opportunities_opportunity', 'eligible_nationalities'),
        ('opportunities_opportunity', 'excluded_nationalities'),
        ('opportunities_opportunity', 'compensation_amount'),
        ('opportunities_opportunity', 'compensation_currency'),
        ('opportunities_opportunity', 'compensation_period'),
        ('opportunities_opportunity', 'compensation_status'),
        ('opportunities_opportunity', 'duration'),
        ('opportunities_opportunity', 'employment_type'),
        ('opportunities_opportunity', 'experience_requirement'),
        ('opportunities_opportunity', 'location'),
        ('opportunities_opportunity', 'minimum_experience_years'),
        ('opportunities_opportunity', 'required_skills'),
        ('opportunities_opportunity', 'work_mode'),
        ('scholarships_scholarship', 'status'),
        ('student_education', 'student_profile_id'),
        ('student_skills', 'student_profile_id'),
        ('student_work_experience', 'student_profile_id')
)
SELECT expected.table_name || '|' || expected.column_name || '|'
    || CASE WHEN actual.column_name IS NULL THEN 'missing' ELSE 'present' END
FROM expected
LEFT JOIN information_schema.columns AS actual
  ON actual.table_schema = 'public'
 AND actual.table_name = expected.table_name
 AND actual.column_name = expected.column_name
ORDER BY expected.table_name, expected.column_name;
'@

    $step = 'production read-only diagnosis'
    $productionMigrations = Invoke-ReadOnlyQuery $migrationSql
    $productionSummary = Invoke-ReadOnlyQuery $scholarshipSummarySql
    $productionSourceStatuses = Invoke-ReadOnlyQuery $sourceStatusSql
    $productionSchemaChecks = Invoke-ReadOnlyQuery $schemaCheckSql
    $productionTableCount = [int](Invoke-ReadOnlyQuery $localTableCountSql)[0]

    $step = 'restored snapshot read-only comparison'
    $env:PGHOST = 'localhost'
    $env:PGPORT = '5432'
    $env:PGUSER = $localUser
    $env:PGPASSWORD = $localPassword
    $env:PGDATABASE = $restoreDatabase
    $env:PGSSLMODE = 'prefer'
    $env:PGAPPNAME = 'gofer-backup-restore-verification'

    $restoredMigrations = Invoke-ReadOnlyQuery $migrationSql
    $restoredSummary = Invoke-ReadOnlyQuery $scholarshipSummarySql
    $restoredSourceStatuses = Invoke-ReadOnlyQuery $sourceStatusSql
    $restoredSchemaChecks = Invoke-ReadOnlyQuery $schemaCheckSql
    $restoredTableCount = [int](Invoke-ReadOnlyQuery $localTableCountSql)[0]

    $migrationsMatch = @(Compare-Object $productionMigrations $restoredMigrations).Count -eq 0
    $schemaMatches = @(Compare-Object $productionSchemaChecks $restoredSchemaChecks).Count -eq 0
    $summaryMatches = @(Compare-Object $productionSummary $restoredSummary).Count -eq 0
    $sourceStatusesMatch = @(Compare-Object $productionSourceStatuses $restoredSourceStatuses).Count -eq 0
    $tableCountsMatch = $productionTableCount -eq $restoredTableCount

    $expectedMigrations = @(
        'accounts|0003_securityauditevent',
        'opportunities|0005_opportunity_documents_required_and_more',
        'opportunities|0006_opportunity_management_mvp',
        'scholarships|0004_opportunity_management_mvp',
        'students|0003_education_skill_workexperience'
    )
    $migrationReport = foreach ($expected in $expectedMigrations) {
        if ($productionMigrations -contains $expected) {
            "$expected|applied"
        }
        else {
            "$expected|not-applied"
        }
    }

    $step = 'sanitized verification report'
    $fileInfo = Get-Item $backupPath
    $hash = (Get-FileHash $backupPath -Algorithm SHA256).Hash
    $reportLines = @(
        'Gofer PostgreSQL backup verification',
        "Timestamp UTC: $timestamp",
        "Database: gofere",
        "PostgreSQL server version number: $productionVersion",
        "Backup format: pg_dump custom archive with blobs",
        "Backup size bytes: $($fileInfo.Length)",
        "Backup SHA-256: $hash",
        'Archive validation: pg_restore --list succeeded',
        "Archive public table entries: $archivePublicTableCount",
        "Local restore database: $restoreDatabase",
        'Local restore: pg_restore --exit-on-error succeeded',
        "Restored public table count: $restoredTableCount",
        "Production public table count: $productionTableCount",
        "Table counts match: $tableCountsMatch",
        "Production/restore migration history matches: $migrationsMatch",
        "Production/restore expected schema checks match: $schemaMatches",
        "Production/restore scholarship summary matches: $summaryMatches",
        "Production/restore source-status summary matches: $sourceStatusesMatch",
        '',
        'Expected migration status in production snapshot:'
    )
    $reportLines += $migrationReport
    $reportLines += @('', 'Production scholarship counts (metric|count):')
    $reportLines += $productionSummary
    $reportLines += @('', 'Published scholarship source statuses (status|source_status|records|scholarships):')
    $reportLines += $productionSourceStatuses
    $reportLines += @('', 'Expected schema presence (table|column|status):')
    $reportLines += $productionSchemaChecks
    $reportLines += @('', 'Backup folder ACL: current user and SYSTEM only')

    [IO.File]::WriteAllLines($reportPath, [string[]]$reportLines, [Text.Encoding]::UTF8)

    Write-Output 'Backup, archive validation, and local restore succeeded.'
    Write-Output ("Backup size bytes: {0}" -f $fileInfo.Length)
    Write-Output ("Backup SHA-256: {0}" -f $hash)
    Write-Output ("Archive public table entries: {0}" -f $archivePublicTableCount)
    Write-Output ("Restored public table count: {0}" -f $restoredTableCount)
    Write-Output ("Source/restore table counts match: {0}" -f $tableCountsMatch)
    Write-Output ("Production/restore migration history matches: {0}" -f $migrationsMatch)
    Write-Output ("Production/restore expected schema checks match: {0}" -f $schemaMatches)
    Write-Output 'Sanitized scholarship counts and source-status aggregates:'
    $productionSummary | ForEach-Object { Write-Output $_ }
    $productionSourceStatuses | ForEach-Object { Write-Output $_ }
    Write-Output ("Sanitized report: {0}" -f $reportPath)
}
catch {
    Write-Output ("Backup workflow stopped during: {0}" -f $step)
    $sanitizedException = [string]$_.Exception.Message
    $sanitizedException = [regex]::Replace(
        $sanitizedException,
        '(?i)(postgres(ql)?://)[^\s]+',
        '$1<redacted>'
    )
    $sanitizedException = [regex]::Replace(
        $sanitizedException,
        '(?i)(password\s*[=:]\s*)[^\s]+',
        '$1<redacted>'
    )
    if ($sanitizedException.Length -gt 500) {
        $sanitizedException = $sanitizedException.Substring(0, 500)
    }
    if (-not [string]::IsNullOrWhiteSpace($sanitizedException)) {
        Write-Output ("Sanitized failure detail: $sanitizedException")
    }
    Write-Output 'No production rows were modified by this workflow.'
    Write-Output 'No credential values or database rows were printed.'
    exit 1
}
finally {
    foreach ($name in $pgVariableNames) {
        [Environment]::SetEnvironmentVariable(
            $name,
            $originalPgEnvironment[$name],
            'Process'
        )
    }
    $localPassword = $null
}
