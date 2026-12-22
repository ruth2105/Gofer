# GOFER SCHOLAR Backend API

Django REST API for the GOFER SCHOLAR platform. Exposed routes include cookie-based authentication, public catalogues, student-owned applications and profiles, document uploads, notifications, consultant case review and consultation workflows, and protected administrator management APIs.

## Technology Stack

- **Django 5.0** - Web framework
- **Django REST Framework 3.15.2** - REST API
- **PostgreSQL** - Primary database
- **Simple JWT** - Authentication
- **drf-spectacular** - OpenAPI documentation

## Project Structure

```
backend/
├── apps/                    # Django applications
│   ├── accounts/           # User authentication & management
│   ├── students/           # Student profiles
│   ├── consultants/        # Consultant profiles
│   ├── scholarships/       # Scholarship listings
│   ├── universities/       # University data
│   ├── destinations/       # Study destinations
│   ├── services/           # Consultant services
│   ├── applications/       # Application tracking
│   ├── consultations/      # Consultation bookings
│   ├── documents/          # Document management
│   ├── notifications/      # Notification system
│   └── common/             # Shared utilities
├── config/                  # Django configuration
│   ├── settings/           # Split settings
│   │   ├── base.py         # Shared settings
│   │   ├── development.py  # Development settings
│   │   ├── production.py   # Production settings
│   │   └── test.py         # Test settings
│   ├── urls.py             # URL routing
│   └── wsgi.py             # WSGI application
├── media/                   # User uploaded files
├── static/                  # Static files
├── tests/                   # Test suite
├── scripts/                 # Utility scripts
├── requirements/            # Python dependencies
│   ├── base.txt            # Base requirements
│   ├── development.txt     # Dev requirements
│   └── production.txt      # Production requirements
├── manage.py               # Django management
├── .env                    # Environment variables (not in git)
└── .env.example            # Example environment file

```

## Setup Instructions

### Prerequisites

1. **Python 3.12+**
   ```powershell
   python --version
   ```

2. **PostgreSQL 14+**
   - Download from: https://www.postgresql.org/download/windows/
   - During installation, note your PostgreSQL password
   - Ensure PostgreSQL service is running

3. **Git** (for version control)

### Installation Steps

#### 1. PostgreSQL Database Setup

After installing PostgreSQL, create the database and user:

```powershell
# Connect to PostgreSQL (use the password you set during installation)
psql -U postgres

# In the PostgreSQL prompt, run these commands. Set a unique local password
# when prompted; do not reuse a shared or production credential.
CREATE DATABASE gofer_exam_db;
CREATE USER gofer_exam_user;
\password gofer_exam_user
ALTER ROLE gofer_exam_user SET client_encoding TO 'utf8';
ALTER ROLE gofer_exam_user SET default_transaction_isolation TO 'read committed';
ALTER ROLE gofer_exam_user SET timezone TO 'UTC';
GRANT ALL PRIVILEGES ON DATABASE gofer_exam_db TO gofer_exam_user;
\q
```

#### 2. Virtual Environment Setup

```powershell
# Navigate to backend directory
cd c:\Users\user\Desktop\abc\gofer-exam\backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# If you get an execution policy error, run:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

#### 3. Install Dependencies

```powershell
# Upgrade pip
python -m pip install --upgrade pip

# Install requirements
pip install -r requirements\base.txt

# For development (includes testing and debugging tools)
pip install -r requirements\development.txt
```

#### 4. Environment Configuration

Create `backend\.env` from `.env.example` only if it does not already exist, then
set the local database password you chose above. Never overwrite an existing
environment file:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

In `backend\.env`, configure at least:
```ini
DJANGO_SETTINGS_MODULE=config.settings.development
DB_PASSWORD=your-unique-local-database-password
```

#### 5. Run Migrations

```powershell
# Create database tables
python manage.py makemigrations
python manage.py migrate
```

#### 6. Create Superuser

```powershell
# Create an admin account
python manage.py createsuperuser
# Enter email, first name, last name, and password when prompted
```

#### 7. Run Development Server

```powershell
# Start the Django development server
python manage.py runserver

# Server will be available at: http://localhost:8000
# Admin panel: http://localhost:8000/admin
# API docs: http://localhost:8000/api/v1/docs
```

## API Documentation

Once the server is running, access interactive API documentation:

- **Swagger UI**: http://localhost:8000/api/v1/docs
- **ReDoc**: http://localhost:8000/api/v1/redoc
- **OpenAPI Schema**: http://localhost:8000/api/v1/schema

## API Endpoints

### Authentication
- `POST /api/v1/auth/register/` - Create an unverified student account and request a verification email; does not sign in or set session cookies
- `POST /api/v1/auth/verify-email/` - Verify an account using the one-time token sent by email
- `POST /api/v1/auth/resend-verification/` - Request a verification email (account status is not disclosed)
- `POST /api/v1/auth/login/` - User login; sets HttpOnly JWT cookies
- `POST /api/v1/auth/token/refresh/` - Refresh the HttpOnly access cookie
- `POST /api/v1/auth/logout/` - Clear cookies and blacklist the refresh token

### User Management
- `GET /api/v1/auth/me/` - Get current user profile
- `PATCH /api/v1/auth/me/` - Update current user profile

### Country Registry
- `GET /api/v1/countries/` - List active ISO 3166-1 countries and territories, including alpha-2/alpha-3 codes, names, and flag emojis
- The country registry is read-only through the public API; administrators manage entries through Django Admin.
- Run `python manage.py import_countries` to import or update the bundled `pycountry` registry. The command does not delete entries or change active status.
- Region and subregion values remain blank until populated from a separately verified geographical dataset.

### Student Applications
- `GET /api/v1/applications/` - List the authenticated student's applications
- `POST /api/v1/applications/` - Create a draft for one university or published scholarship
- `GET /api/v1/applications/{id}/` - Retrieve an owned application
- `PATCH /api/v1/applications/{id}/` - Edit an owned draft
- `POST /api/v1/applications/{id}/submit/` - Mark a draft as submitted to the provider
- `POST /api/v1/applications/{id}/withdraw/` - Withdraw an owned submitted application

Application records are scoped to the authenticated student. Students cannot set the owner,
consultant, staff notes, or workflow status directly. Marking an application as submitted only
updates the student's tracker; it does not send an application to an institution.

### Consultant Application Review
- `GET /api/v1/applications/consultant/assigned/` - List only applications assigned to the authenticated consultant
- `POST /api/v1/applications/consultant/assigned/{id}/start-review/` - Move an assigned submitted application into review, with an optional student-visible note
- The review action does not make admission decisions; administrators continue to manage final application decisions.

### Administrator Application Management
- `GET /api/v1/applications/admin/applications/` - List and search applications, with status, type, consultant, and ordering filters
- `GET /api/v1/applications/admin/applications/{id}/` - Retrieve an application
- `PATCH /api/v1/applications/admin/applications/{id}/` - Update its status, assigned active consultant, or internal notes
- These endpoints require an administrator account. Status changes are added to application history and notify the student; assignments notify the consultant. Updates are recorded in the security audit log.

### Student Profiles
- `GET /api/v1/students/me/` - Retrieve the authenticated student's profile
- `PATCH /api/v1/students/me/` - Update the authenticated student's profile
- `GET /api/v1/students/me/completion/` - Get profile completion and missing fields

Student profiles accept `nationality_country` and `residence_country` as active ISO alpha-2
country codes. Existing free-text `nationality` and `country` fields remain available for
backward compatibility and are synchronized to the registered country name when a registry
reference is supplied.

### Consultations
- `GET /api/v1/consultations/consultants/` - List verified, available consultants for student accounts
- `GET /api/v1/consultations/` - List the authenticated student's consultation requests
- `POST /api/v1/consultations/` - Request a consultation; the request remains pending until confirmed
- `POST /api/v1/consultations/{id}/cancel/` - Cancel an owned upcoming request
- `POST /api/v1/consultations/{id}/feedback/` - Rate a completed consultation once
- `GET /api/v1/consultations/consultant/assigned/` - List consultations assigned to the authenticated consultant
- `POST /api/v1/consultations/consultant/assigned/{id}/confirm/` - Confirm a pending request and optionally provide a meeting URL
- `POST /api/v1/consultations/consultant/assigned/{id}/cancel/` - Cancel an upcoming assigned request
- `POST /api/v1/consultations/consultant/assigned/{id}/complete/` - Record a completed session, private notes, and action items

Booking times include an IANA time zone. The API rejects past requests and overlapping pending or
confirmed bookings for the same consultant. This is a manual request-and-confirm workflow; it does
not synchronize external calendars, send reminders, or process consultation payments.

### Scholarships
- `GET /api/v1/scholarships/` - List published scholarships (with filters)
- `GET /api/v1/scholarships/{slug}/` - Get a published scholarship
- `GET /api/v1/scholarships/eligible-for-me/` - Get current open scholarships with personalized eligibility results (authenticated students only)
- Filters: `country`, `type`, `level`, `status`, `is_featured`, `search`, `ordering`
- Scholarship records are drafts by default. Administrators can manage them through the protected admin API and dashboard before they are visible through the public API.
- To add a scholarship manually, provide its official source page. The form creates an unverified source record; verify that record in Opportunity Source Records before publishing. A submitted publish flag is intentionally ignored until source verification succeeds.
- Personalized matching uses structured country, degree, GPA, and field-of-study data. Missing or unconfirmed details are reported for verification; free-text eligibility descriptions are not interpreted.

### Opportunities
- `GET /api/v1/opportunities/` - List published opportunities
- `GET /api/v1/opportunities/{slug}/` - Get a published opportunity
- `POST`, `PUT`, `PATCH`, and `DELETE` on the opportunity routes require an authenticated administrator.
- Filters: `category`, `country`, `level`, `status`, `is_featured`, `search`, `ordering`
- Opportunities are drafts by default. Administrators can manage them through the protected admin API and dashboard.
- Collected source records remain private until an administrator links them to a scholarship or opportunity and verifies them. Opportunities linked to collected records cannot be published unless all linked source records are verified and available.
- The public API excludes unpublished opportunities and any opportunity linked to an unverified, incomplete, or unavailable source record.

### Telegram announcement intake

- `POST /api/v1/integrations/telegram/webhook/` accepts `channel_post` and `edited_channel_post` updates from the configured public channel. It verifies Telegram's `X-Telegram-Bot-Api-Secret-Token` header, deduplicates updates and messages, stores bounded text/captions, and records attachment types without downloading files or retaining Telegram file IDs.
- Configure `TELEGRAM_CHANNEL_USERNAME=@goferscholars`, the channel's numeric `TELEGRAM_CHANNEL_ID`, and a private `TELEGRAM_WEBHOOK_SECRET`; the webhook returns `503` until the channel ID and secret are configured and ignores posts whose username or numeric ID does not match.
- Keep `TELEGRAM_BOT_TOKEN` and all other credentials only in an untracked local environment or secret store. The webhook handler does not use the bot token to authenticate incoming posts. The read-only readiness command uses it for Telegram's `getMe`, `getChat`, `getChatMember`, and `getWebhookInfo` methods and never prints credentials, the configured webhook URL, or API error details.
- The bot must be added as an administrator of `@goferscholars` so Telegram can deliver channel posts; it does not need permission to publish. Register the webhook with `TELEGRAM_WEBHOOK_URL`, the same secret as `TELEGRAM_WEBHOOK_SECRET`, and `allowed_updates` containing `channel_post` and `edited_channel_post`. Telegram does not return the registered secret from `getWebhookInfo`, so confirm that value in the private setup process.
- Django's `config.settings.test` and `config.settings.integration` both load the ignored `backend/.env` through python-decouple. Tests intentionally use mocked services; for Telegram readiness use `config.settings.integration`, which refuses `DATABASE_URL` and uses only in-memory SQLite. From `backend`, run `python manage.py telegram_integration_readiness --settings=config.settings.integration`. The command refuses other settings or non-ephemeral databases, checks only whether local variables are configured (never their values), and makes read-only Telegram API calls only when a bot token is present. It never registers or changes a webhook.
- Put non-empty `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `TELEGRAM_CHANNEL_ID`, `TELEGRAM_WEBHOOK_URL`, and `TELEGRAM_SEARCH_API_KEY` values in your untracked `backend/.env`; keep `TELEGRAM_CHANNEL_USERNAME=@goferscholars`. Use the channel's negative numeric Telegram chat ID and the exact HTTPS webhook endpoint URL. The readiness check cannot confirm the registered webhook secret; set the same secret during private webhook registration.
- New and edited posts are deterministically extracted into `TelegramAnnouncementDraft`. A scheduled `process_telegram_submissions` command searches Brave Web Search and saves bounded result links/snippets and field comparisons. Set `TELEGRAM_SEARCH_API_KEY` in the backend web service and the `gofer-telegram-verification` Render cron environment. The cron is configured for every 15 minutes; local processing can be run with `python manage.py process_telegram_submissions --limit 20`.
- Search snippets are discovery evidence only; Gofer does not fetch arbitrary result pages or claim that a search result proves a listing is official. An administrator must open and compare the official provider page. Before verification, register and activate that provider domain in **Admin Dashboard → Sources & collection**. The Telegram dashboard records the admin verifier, source link, and processing/moderation history.
- Verification, approval, and publication are separate steps. Scholarships are created in the existing Scholarship catalogue; jobs, internships, fellowships, grants, training, competitions, exchanges, conferences, volunteering, and other opportunities use the existing Opportunity catalogue. The existing verified-source rules still gate publication; Telegram does not automatically publish anything.

### Scheduled background work

The current Render blueprint defines three cron jobs:

Each cron service uses `config.settings.production`, so it must also receive
`GOFER_FRONTEND_URL`, `EMAIL_BACKEND`, `GOFER_EMAIL_FROM`, and a private
`BREVO_API_KEY`; otherwise production settings reject the job before its
management command starts. The blueprint specifies Render's Starter plan for
these cron services; do not provision them or upgrade plans without cost
approval.

- `process_telegram_submissions --limit 20` every 15 minutes.
- Scholarship and opportunity source collection every 6 hours. Each run idempotently registers the reviewed official source definitions as inactive, then collects only active sources whose configured interval is due. An administrator must review and activate each source; collection never verifies or publishes records automatically.
- `publish_collected_scholarships` is a review-queue summary only. Its legacy `--apply` flag is disabled; source verification and publication must be performed by an administrator through the review workflow.
- `maintain_opportunities` daily at 00:15 UTC to expire past-deadline listings and record expiry events.

Concurrent runs for the same source are skipped and recorded as cancelled. A run still marked `RUNNING` after 30 minutes is recorded as failed before another run starts. Collection stages records for review; it does not publish them automatically. The maintenance job does not send deadline reminders.
- The existing daily `maintain_opportunities` job also marks Telegram submissions with past extracted deadlines as `EXPIRED`, records the expiry event, and expires/unpublishes their linked catalogue records.
- Telegram media file contents, Telegram bot confirmation messages, and public-channel reposting are not currently implemented. Channel posts and forward metadata are retained for admin review; forwarded posts and third-party links are not official verification.
- Automated tests can mock Telegram webhook updates and Brave responses. Do not send public Telegram messages in tests. Migration `0009_telegramsubmissionevent_and_more` adds draft extraction/verification/review fields and a submission-event history table; it must be reviewed and applied through the normal approved deployment process, not manually against production.
- Local smoke test: configure a local-only `TELEGRAM_WEBHOOK_SECRET` and matching negative numeric `TELEGRAM_CHANNEL_ID` in an untracked backend environment file, apply migrations only to a disposable local/test database, run Django and the frontend, then POST a sample Telegram update to `http://127.0.0.1:8000/api/v1/integrations/telegram/webhook/` with the `X-Telegram-Bot-Api-Secret-Token` header and matching `chat.id`. Run `python manage.py process_telegram_submissions --limit 20`, sign in as a local admin, and open **Telegram submissions**. A real Brave search additionally requires a privately configured `TELEGRAM_SEARCH_API_KEY`; automated tests use mocked responses and do not call Telegram or Brave.

### Universities
- `GET /api/v1/universities/` - List universities
- `GET /api/v1/universities/{slug}/` - Get university details

### Destinations
- `GET /api/v1/destinations/` - List study destinations
- `GET /api/v1/destinations/{slug}/` - Get destination details

Public university and destination endpoints return active records only. Administrators
can manage those catalogues in the protected admin API and dashboard; archiving changes
the active flag rather than deleting records.

Services are exposed through the public catalogue API. Authenticated document routes
support upload, metadata management, download, and consultant/admin verification, with
access scoped to the owner, assigned consultants, and administrators. Notification
routes let each user list, read, and count only their own notifications. The default
media storage is local under `MEDIA_ROOT` (`backend/media`); production uploads require
a persistent volume or a configured private object-storage backend. Consultant profiles
are exposed only as a limited directory of verified consultants for student consultation
requests.

## Authentication

The API uses JWT (JSON Web Tokens) stored in HttpOnly cookies. JWT values are never
returned in login, registration, or refresh JSON responses.

### Login and cookies

```bash
POST /api/v1/auth/login/
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "your_password"
}

Response:
{
  "user": {
    "id": "uuid",
    "email": "user@example.com",
    "first_name": "John",
    "last_name": "Doe",
    "role": "STUDENT"
  }
}
```

### Browser sessions

The response sets `access_token` and `refresh_token` as HttpOnly cookies. Token values
are not returned in JSON. Browser clients send cookies with credentials, and unsafe
requests must include the CSRF token returned by `GET /api/v1/auth/csrf/` in the
`X-CSRFToken` header.

### Email and phone verification

- `GET /api/v1/auth/me/` reports `is_verified` for email and `phone_verified` for the current phone number. Changing the phone number clears its verified status; phone verification does not change existing sign-in rules.
- Email verification uses a random, one-use link token stored as a SHA-256 digest and expires after 60 minutes. Resend requests are rate-limited and use a generic response that does not confirm whether an account exists or whether a provider delivered the message. Password reset uses Django's one-hour, one-use reset token. Both use the configured Django email backend.
- Production Render configuration selects `config.email_backends.brevo.BrevoEmailBackend`; production settings reject console/file/dummy email backends. Set `BREVO_API_KEY` privately and verify the configured `GOFER_EMAIL_FROM` sender/domain with Brevo. A provider accepting an email is not proof it reached an inbox.
- Phone OTP endpoints require an authenticated account and CSRF protection: `POST /api/v1/auth/phone/send-otp/` accepts `phone_number`; `POST /api/v1/auth/phone/verify-otp/` accepts a six-digit `code`. Ethiopian mobile numbers are normalized to `+251` format. OTPs expire after five minutes, are stored using Django's password hash, are single-use, and are limited to five failed attempts. Resends have a 60-second cooldown and a three-per-hour per-account limit, with additional API throttles.
- SMS transport uses SMSHub Ethiopia's HTTPS JSON API (`POST https://api.smshub.et/api/sms`) with a Bearer API key. Configure `SMSHUB_API_KEY` privately; never put the key in source control or frontend settings. Django continues to generate, hash, expire, rate-limit, and verify OTPs locally. SMSHub's `200` response means the message was queued, not confirmed delivered. Sending requires an SMSHub account with phone verification, approved KYC, and available credits; review its [API documentation](https://smshub.et/docs) and test messaging with an authorized recipient.
- Automated email/SMS tests mock providers and never send external messages. Actual inbox/SMS delivery needs authorized, reachable test destinations and provider credentials. Provider acceptance alone is not a delivered message.

#### Local provider integration testing

Use the ignored `backend/.env` file for private, non-production values. Required values
are `BREVO_API_KEY`, `GOFER_EMAIL_FROM` (a sender verified with Brevo), and
`SMSHUB_API_KEY`. The integration settings use the real Brevo backend, read the
SMSHub key from the environment, and hardcode one in-memory SQLite database; they
refuse a configured `DATABASE_URL`. Ordinary test settings continue to use locmem email.

From `backend` in PowerShell, check readiness without sending:

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.integration"
python manage.py provider_integration_readiness
```

The command reports presence/format statuses only; it does not display configured
addresses or credential values, contact either provider, or apply migrations. A
syntactically valid key does not verify SMSHub account approval, KYC, or credit balance.

Only after reviewing readiness, confirming SMSHub account approval and credits, and
authorizing a live test to a recipient you control, start the isolated server:

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.integration"
python manage.py run_provider_integration_server --confirm-smshub-live-sms-test
```

This command requires all provider settings, migrates only its in-memory SQLite
database in the same process, and binds a single-threaded, no-reload server to
`127.0.0.1:8000`. Its database disappears when the process exits. It never sends
email or SMS on startup. The explicit confirmation flag is required because a
phone-verification request made against this server sends a real SMS and may spend
SMSHub credits. Confirm account approval, KYC, credits, and consent to use the test
recipient first. No production settings or database are changed by these commands.

### Token Lifecycle

- **Access Token**: Valid for 15 minutes
- **Refresh Token**: Valid for 7 days
- Refresh tokens are rotated on each use and old ones are blacklisted.
- Logout clears both cookies and blacklists the submitted refresh token.

## User Roles

1. **STUDENT** - Regular student users
2. **CONSULTANT** - Study abroad consultants
3. **ADMIN** - Platform administrators
4. **SUPERADMIN** - Full system access

## Development Commands

```powershell
# Create new app
python manage.py startapp app_name apps/app_name

# Make migrations
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Run development server
python manage.py runserver

# Run tests
pytest

# Run tests with coverage
pytest --cov=apps --cov-report=html

# Code formatting
black apps/
isort apps/

# Linting
flake8 apps/

# Django shell
python manage.py shell

# Database shell
python manage.py dbshell

# Collect static files (production)
python manage.py collectstatic
```

## Testing

```powershell
# Run all tests
python manage.py test

# Run specific app tests
python manage.py test apps.accounts
```

## Reference Data

Do not seed invented scholarships, universities, opportunities, or user accounts.
To import or update the standardized ISO country registry:

```powershell
python manage.py import_countries
```

## Environment Variables

Use `backend\.env.example` as a reference when creating `backend\.env`. Never
commit the latter or copy production credentials into a development environment.

```ini
# Required
DJANGO_SETTINGS_MODULE=config.settings.development
SECRET_KEY=your-secret-key
DB_NAME=gofer_exam_db
DB_USER=gofer_exam_user
DB_PASSWORD=your-unique-local-database-password
DB_HOST=localhost
DB_PORT=5432

# Optional
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:3000
GOFER_FRONTEND_URL=http://localhost:3000
TELEGRAM_CHANNEL_USERNAME=@goferscholars
# Configure these privately; do not place real credentials in this file.
TELEGRAM_BOT_TOKEN=
TELEGRAM_WEBHOOK_SECRET=
TELEGRAM_CHANNEL_ID=
TELEGRAM_WEBHOOK_URL=
# Optional until official-source search is enabled; configure privately.
TELEGRAM_SEARCH_API_KEY=
EMAIL_VERIFICATION_TOKEN_TTL_MINUTES=60
EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS=60
PHONE_OTP_TTL_MINUTES=5
PHONE_OTP_RESEND_COOLDOWN_SECONDS=60
PHONE_OTP_MAX_SENDS_PER_HOUR=3
PHONE_OTP_MAX_ATTEMPTS=5

# Brevo: set its API key privately and use a sender on a verified domain.
EMAIL_BACKEND=config.email_backends.brevo.BrevoEmailBackend
BREVO_API_KEY=
GOFER_EMAIL_FROM=no-reply@YOUR_VERIFIED_DOMAIN

# Alternatively, configure a real TLS/SSL SMTP backend.
# EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.your-provider.example
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=your-provider-username
EMAIL_HOST_PASSWORD=your-provider-password
EMAIL_TIMEOUT=10

# Optional SMSHub Ethiopia SMS configuration; add the key privately.
SMSHUB_API_KEY=
SMS_TIMEOUT=10
```

Development uses Django's console email backend by default; verification messages
are printed to the backend console and are not delivered to an inbox. Production
requires an explicitly configured real delivery backend and sender; SMTP must use
TLS/SSL, and the Render Brevo configuration requires its API key. A provider
acceptance is not proof of inbox delivery; confirm provider logs and the mailbox
before inviting real users. Registration returns an error if the configured
backend rejects the verification message. A created but unverified account can
request a fresh message from the sign-in page.
The verification and resend endpoints are rate-limited with Django REST Framework
scoped throttles. Configure a shared Django cache for consistent limits across
multiple production workers.

## Troubleshooting

### PostgreSQL Connection Issues

1. Ensure PostgreSQL service is running:
   ```powershell
   Get-Service postgresql*
   ```

2. Test connection:
   ```powershell
   psql -U gofer_exam_user -d gofer_exam_db
   ```

3. Check `.env` database credentials match PostgreSQL setup

### Virtual Environment Issues

If activation fails:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Migration Issues

Inspect migration state and planned operations before diagnosing a migration issue.
Do not reset or fake migration history on a database containing data:
```powershell
python manage.py showmigrations
python manage.py migrate --plan
```

### Port Already in Use

Change port:
```powershell
python manage.py runserver 8001
```

## Production Deployment

For production deployment:

1. Set `DJANGO_SETTINGS_MODULE=config.settings.production`
2. Configure production environment variables
3. Set up SSL/TLS certificates
4. Run `collectstatic`; production serves Django static assets through WhiteNoise. User
   uploads still require persistent storage, which must be configured and verified separately.
5. Set up email service (SendGrid, AWS SES, etc.)
6. Enable database backups
7. Configure logging and monitoring
8. Use gunicorn or similar WSGI server
9. Set up reverse proxy (nginx)

The Render API start command in `render.yaml` runs migrations at service startup.
Before migrating a database containing user data, inspect the migration and confirm
an available backup and recovery path. The included free database is temporary
and is not suitable for production data or durable document storage.

On Render's Free web plan, Shell access and one-off jobs are unavailable. For a
first administrator, set `GOFER_INITIAL_ADMIN_EMAIL` and
`GOFER_INITIAL_ADMIN_PASSWORD` privately on the API service before a deployment.
The startup command runs `bootstrap_initial_admin` after migrations. It requires a
16-character minimum password that passes Django's validators, creates an account
only when no active superuser exists, and never promotes an existing account. It
does not log the password. Remove both variables after the initial superuser is
created; if either value is invalid or the email is already in use, the command
logs a clear error and continues without creating an administrator.

## Contributing

1. Create feature branch: `git checkout -b feature/your-feature`
2. Make changes and test
3. Run tests: `pytest`
4. Format code: `black apps/ && isort apps/`
5. Commit changes: `git commit -m "Add feature"`
6. Push branch: `git push origin feature/your-feature`
7. Create Pull Request

## License

Proprietary - GOFER SCHOLAR Platform

## Support

For issues or questions, contact the development team.
