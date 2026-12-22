# Gofer Scholar on OCI Always Free

This bundle prepares a single Ubuntu 24.04 ARM64 VM deployment. It does not
provision OCI resources, configure DNS, read local secrets, connect to Render,
run migrations, seed data, or switch production traffic.

## Zero-cost gate (must pass before provisioning)

Use the OCI Console in the tenancy's home region. Confirm that:

1. The VM.Standard.A1.Flex shape and Ubuntu image are marked Always Free
   eligible in this specific account and region, and available capacity exists.
2. The instance uses no more than 2 OCPUs and 12 GB RAM total. The current OCI
   Always Free documentation describes 1,500 OCPU-hours and 9,000 GB-hours a
   month for A1; the Console's Always Free eligibility label and estimate take
   precedence.
3. Combined boot and block volumes remain within the 200 GB Always Free
   allowance. The default boot volume is sufficient to begin; do not attach
   extra storage until the total is checked.
4. The selected public IP, networking, DNS, and any optional Object Storage
   configuration show no charge. The documentation alone cannot verify the
   account's remaining quota or the billable status of an individual resource.
5. No upgrade, trial credit, paid resource, or paid fallback is required.

If any check fails or capacity is unavailable, stop. Do not upgrade the
tenancy, use paid resources, or continue with a paid alternative. A1 resources
must be in the tenancy's home region. OCI may reclaim an Always Free instance
if its utilization meets the documented idle-instance reclamation criteria.
The requested home region is `ca-montreal-1` (Canada Southeast/Montreal); verify
that the OCI tenancy Console shows this as its actual home region.

## What this provides

- Nginx serves Django static files and reverse-proxies all application/API
  requests to Next.js. The Next.js fallback rewrite then
  forwards unmatched `/api/v1/` paths to Django, preserving existing Next API
  route handlers and cookie-based authentication.
- Django/Gunicorn, Next.js, PostgreSQL, scheduled source collection,
  maintenance, Telegram submission processing, and daily local backups run
  under systemd.
- Uploads live under `/var/lib/gofer/media`; collected static files live under
  `/var/lib/gofer/staticfiles`. Nginx deliberately does not expose `/media/`
  directly because student documents are private; downloads must use the
  authenticated Django document-download endpoint.
- PostgreSQL listens only on localhost. SSH password/root login is disabled
  by the bootstrap after validating the SSH daemon configuration.

## Before launch

The requested source is the current local working tree, including its
uncommitted and untracked application changes and migrations. Preserve that
state and do not commit or push it. Package this exact working tree for the VM;
exclude `.env*`, `backend/.env`, virtual environments, `node_modules`, and
build caches. Do not substitute remote `master`, which may not contain the
local changes.

The user has confirmed that `goferscholar.duckdns.org` is registered in their
DuckDNS account. A prior public DNS lookup returned NXDOMAIN; this only means
there was no public DNS record at lookup time and does not contradict
registration. Since no OCI instance or public IP has been approved or created,
the updater cannot publish the instance address yet. Do not purchase a domain
or paid DNS service. Use this single hostname for both the frontend and
`/api/v1/`; Nginx sends requests to Next.js and the existing Next.js fallback
rewrite proxies unmatched API requests to Django, preserving same-origin
HttpOnly-cookie and CSRF behavior. There is no separate API hostname.

After the user confirms the complete OCI configuration is Always Free and has
a $0/month estimate, add the DuckDNS updater environment file from
`duckdns-environment.template` as `/etc/gofer-scholar/duckdns.env` with mode
`0640` and owner `root:gofer`. Enter the token only on the VM, never in chat or
Git. The updater uses verified HTTPS, keeps the token out of process arguments,
and never logs the token or full response. Enable its systemd timer only after
the instance's public IP is approved and available. Wait until DNS resolves to the instance before requesting the Let's
Encrypt certificate.

Obtain the trusted administrator IPv4 CIDR. Configure only public ingress for
that CIDR on SSH, and 80/443 on the VCN security list or network security group.
Do not expose PostgreSQL port 5432. Point the DuckDNS `A` record to the instance
public IPv4 only after checking the zero-cost gate and creating the approved
instance. Use Let's Encrypt for HTTPS after DNS resolves.

Before any database work, use the protected source and target URLs to run
`scripts/restore-and-verify.py` from the VM. It creates a custom-format Render
backup, verifies the archive, refuses to restore into a non-empty target, and
restores transactionally without `--clean`, `--create`, owner changes, or
ACL changes. It then compares source/target Django migration records and
per-table row counts without displaying record contents. Keep Render intact.
Run this during a short source write-freeze so concurrent production writes
cannot make the final table-count comparison ambiguous. Keep the existing app
available for reads if the hosting platform permits; do not switch traffic
during the restore/verification window.
Review `python manage.py migrate --plan` against the restored database. Do not
apply any migration until the backup and restore are verified and every
pending migration has been reviewed for destructive operations.

Enter the URLs in a private shell without echoing them; do not put them in
command arguments or shell history:

```bash
read -rsp 'Render PostgreSQL URL: ' SOURCE_DATABASE_URL; export SOURCE_DATABASE_URL; echo
read -rsp 'Empty OCI PostgreSQL URL: ' TARGET_DATABASE_URL; export TARGET_DATABASE_URL; echo
python3 deploy/oci/scripts/restore-and-verify.py
unset SOURCE_DATABASE_URL TARGET_DATABASE_URL
```

The script requires `pg_dump`, `pg_restore`, and `psql` compatible with the
PostgreSQL servers. The target database must already exist and be empty. It
does not create, drop, reset, or alter the source database; it restores the
backup into the verified-empty target.
Retain the generated backup and checksum securely until the migration/cutover
is complete.

## Bootstrap the VM

Use a key-based SSH session and keep a second session available. Replace
`ADMIN_SSH_CIDR` with the administrator's current trusted IPv4 CIDR; the script
will enable UFW and disable SSH password authentication. Confirm the OCI VCN
rules also allow your SSH CIDR before running:

```bash
sudo env ADMIN_SSH_CIDR='203.0.113.8/32' bash deploy/oci/scripts/bootstrap-ubuntu.sh
```

The script only supports Ubuntu 24.04 ARM64. It installs OS security updates,
Nginx, PostgreSQL, Python build/runtime dependencies, Certbot, and Node.js 22.
It restricts PostgreSQL to localhost and creates the `gofer` service account
and data directories. It does not create database credentials or application
secrets. Review the script before execution and verify SSH access from a new
session before closing the original.

Set PostgreSQL's role/database credentials interactively on the VM. Do not put
the password in shell history or a command-line argument. Create
`/etc/gofer-scholar/backend.env` and `frontend.env` from the templates in this
directory, then set ownership to `root:gofer` and permissions to `0640`.
Enter secrets directly on the server. Never place real values in Git, chat,
deployment logs, or this repository.

For example, enter PostgreSQL with `sudo -u postgres psql`, create a dedicated
login role, set its password using psql's interactive `\password` command, and
create a new empty database owned by that role. Do not reuse Render's database
password. Construct the local `DATABASE_URL` in the protected backend
environment file; URL-encode any reserved characters in its password.

Set backend values to the chosen HTTPS domain, for example:

- `ALLOWED_HOSTS` to the domain(s) serving the app.
- `GOFER_FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`, and `CSRF_TRUSTED_ORIGINS` to
  the HTTPS frontend origin.
- `DATABASE_URL` to the local PostgreSQL database using SSL.
- `TELEGRAM_WEBHOOK_URL` to
  `https://goferscholar.duckdns.org/api/v1/integrations/telegram/webhook/`.
- The existing Brevo, Telegram, and SMS credentials only if those integrations
  are in use. The bot/channel defaults remain the project's existing settings.

The `LOCAL` storage backend is configured to use persistent VM paths. Keep
uploads in `/var/lib/gofer/media` and include them in backup/restore procedures.
Before cutover, separately copy any existing Render media files into this
directory while preserving their relative paths, and verify the referenced
files privately. If the Render service uses remote storage, use its existing
provider's export/copy procedure instead. This database restore tool does not
copy media; never make the student document directory public.
The daily backup unit stores compressed database and media archives locally,
retains 14 days, and verifies archive readability and checksums. A local backup
on the same VM is not disaster recovery: arrange and verify a second copy in
Always Free-eligible Object Storage only after its eligibility and capacity
are confirmed. Never count that copy as free until OCI explicitly confirms it.

## Application install and services

Install the templates with restrictive permissions, then edit them on the VM:

```bash
sudo install -o root -g gofer -m 0640 deploy/oci/environment.template /etc/gofer-scholar/backend.env
sudo install -o root -g gofer -m 0640 deploy/oci/frontend-environment.template /etc/gofer-scholar/frontend.env
sudo install -o root -g gofer -m 0640 deploy/oci/duckdns-environment.template /etc/gofer-scholar/duckdns.env
sudoedit /etc/gofer-scholar/backend.env
sudoedit /etc/gofer-scholar/frontend.env
sudoedit /etc/gofer-scholar/duckdns.env
```

Place the approved project revision at `/srv/gofer/app` owned by `gofer`, then
as that user:

```bash
cd /srv/gofer/app
python3 -m venv /srv/gofer/venv
/srv/gofer/venv/bin/pip install --upgrade pip
/srv/gofer/venv/bin/pip install -r backend/requirements/production.txt
npm ci
set -a
. /etc/gofer-scholar/frontend.env
set +a
npm run build
```

Before starting services, verify the restored database and review the pending
migration plan as described above. Run `collectstatic --noinput` with the
protected backend environment loaded. Do not run any demo-data seed script.
Install the provided systemd units into `/etc/systemd/system/`, install the
Nginx site as `/etc/nginx/sites-available/gofer-scholar`, confirm its
`server_name` is `goferscholar.duckdns.org`, enable the site, and check
`nginx -t`. Install the Nginx site
with a symlink under `sites-enabled` only after confirming the domain resolves
to the VM. Then run Certbot for the real domain and complete HTTPS
redirect/HSTS setup after certificate issuance. For example:

```bash
sudo certbot --nginx -d goferscholar.duckdns.org --redirect
```

For static collection and the migration plan, run the commands below without
printing the environment file:

```bash
sudo -u gofer /bin/bash -c 'set -a; . /etc/gofer-scholar/backend.env; set +a; cd /srv/gofer/app/backend; /srv/gofer/venv/bin/python manage.py collectstatic --noinput'
sudo -u gofer /bin/bash -c 'set -a; . /etc/gofer-scholar/backend.env; set +a; cd /srv/gofer/app/backend; /srv/gofer/venv/bin/python manage.py migrate --plan'
```

Install the provided units and activate the Nginx site with:

```bash
sudo install -o root -g root -m 0644 deploy/oci/systemd/*.service /etc/systemd/system/
sudo install -o root -g root -m 0644 deploy/oci/systemd/*.timer /etc/systemd/system/
sudo ln -s /etc/nginx/sites-available/gofer-scholar /etc/nginx/sites-enabled/gofer-scholar
sudo nginx -t
sudo systemctl reload nginx
```

After the restored database and application have passed the pre-cutover
checks, enable the services and timers:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now gofer-backend.service gofer-frontend.service
sudo systemctl enable --now gofer-collect-opportunities.timer
sudo systemctl enable --now gofer-collect-scholarships.timer
sudo systemctl enable --now gofer-process-telegram.timer
sudo systemctl enable --now gofer-maintenance.timer gofer-backup.timer
sudo systemctl enable --now gofer-duckdns-update.timer
```

Enable the backend and frontend services only after their environment files,
build, and restored database are verified. Enable the timers for the existing
commands only:

- `collect_opportunity_sources --due-only` (hourly)
- `collect_scholarship_sources --due-only` (hourly)
- `process_telegram_submissions --limit 20` (every five minutes)
- `maintain_opportunities` (daily)
- local database/media backup (daily)

The collection commands leave new items for manual review; no scheduled unit
publishes records. `publish_collected_*` is intentionally not scheduled.

## Cutover and verification

Keep the current Vercel/Render application and source database online while
testing the OCI deployment. Verify all of the following before changing DNS or
webhook traffic:

1. Restore completes into the new database and Django's migration state is
   understood; no source DB or student records were modified.
2. `nginx -t`, `systemctl --failed`, and all service/timer statuses are clean.
3. HTTPS certificate is valid; `/api/v1/health/` responds successfully.
4. Frontend pages, API proxy, login/logout, HttpOnly cookie behavior, CSRF
   rejection/acceptance, admin authorization, document upload/download, and
   static/media URLs work.
5. Brevo delivery and Telegram webhook/processing are tested with existing
   integrations without sending unintended bulk messages.
6. A fresh database/media backup passes archive/checksum verification and a
   test restore to a separate empty database succeeds.
7. Record resource usage and confirm OCI billing remains within the documented
   Always Free quotas.

Only after these checks pass should DNS and the Telegram webhook be changed.
Retain the Render database and existing deployments until the new service has
been verified in production and a rollback window has elapsed.
