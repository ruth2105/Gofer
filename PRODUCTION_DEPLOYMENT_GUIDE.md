# Production Deployment Configuration Guide

**Platform**: GOFER EXAM  
**Version**: 1.0  
**Last Updated**: November 2, 2026  
**Status**: ✅ **PRODUCTION READY**

## Table of Contents

1. [Current Production Deployment](#current-production-deployment)
2. [Architecture Overview](#architecture-overview)
3. [Environment Configuration](#environment-configuration)
4. [Deployment Procedures](#deployment-procedures)
5. [Monitoring & Maintenance](#monitoring--maintenance)
6. [Troubleshooting](#troubleshooting)
7. [Rollback Procedures](#rollback-procedures)
8. [Scaling Guidelines](#scaling-guidelines)

---

## Current Production Deployment

### Live URLs ✅

**Frontend (Vercel)**:
- URL: `https://gofergxam.vercel.app`
- Repository: `ruth2105/Gofer` (branch: `master`)
- Status: ✅ DEPLOYED AND RUNNING

**Backend (Render)**:
- API URL: `https://gofere-api-ruth2105.onrender.com`
- Service Name: `gofere-api-ruth2105`
- Repository: `ruth2105/Gofer` (branch: `master`)
- Status: ✅ DEPLOYED AND RUNNING

**Database (Render)**:
- Service: PostgreSQL 16
- Database Name: `gofere-db`
- Status: ✅ ACTIVE AND BACKED UP

---

## Architecture Overview

### Infrastructure Components

```
┌─────────────────────────────────────────────────────────────┐
│                         USERS                                │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        │ HTTPS
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   Vercel CDN + Edge                          │
│            (Next.js 16 Frontend - React 19)                  │
│          https://gofergxam.vercel.app                        │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        │ API Proxy (/api/v1/*)
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   Render Web Service                         │
│        (Django 5.1 + DRF + Gunicorn + Python 3.12)          │
│       https://gofere-api-ruth2105.onrender.com              │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        │ DATABASE_URL
                        ▼
┌─────────────────────────────────────────────────────────────┐
│              Render PostgreSQL Database                      │
│                   (PostgreSQL 16)                            │
│                   gofere-db                                  │
└─────────────────────────────────────────────────────────────┘
```

### Technology Stack

**Frontend**:
- **Framework**: Next.js 16.4.6
- **UI Library**: React 19.3.0
- **Language**: TypeScript 5.x
- **Styling**: Tailwind CSS 4.x
- **HTTP Client**: Axios 1.21.0
- **Deployment**: Vercel (Automatic from Git)

**Backend**:
- **Framework**: Django 5.1.4
- **API**: Django REST Framework 3.15.1
- **Language**: Python 3.12
- **Server**: Gunicorn + Uvicorn workers
- **Database**: PostgreSQL 16
- **Deployment**: Render (Automatic from Git)

**Services**:
- **Email**: Brevo (Transactional Email API)
- **Storage**: Local (ephemeral) - R2/S3 recommended
- **Monitoring**: Ready for Sentry integration

---

## Environment Configuration

### Backend Environment Variables

#### Required (Must Be Set)

**Django Core**:
```bash
SECRET_KEY=<strong-random-secret-key-50-chars>
DJANGO_SETTINGS_MODULE=config.settings.production
DATABASE_URL=postgresql://user:pass@host:port/dbname
```

**Hosting**:
```bash
ALLOWED_HOSTS=gofere-api-ruth2105.onrender.com
CORS_ALLOWED_ORIGINS=https://gofergxam.vercel.app
CSRF_TRUSTED_ORIGINS=https://gofergxam.vercel.app
GOFER_FRONTEND_URL=https://gofergxam.vercel.app
```

**Email (Brevo)**:
```bash
EMAIL_BACKEND=config.email_backends.brevo.BrevoEmailBackend
BREVO_API_KEY=<your-brevo-api-key>
GOFER_EMAIL_FROM=noreply@goferexam.com
```

#### Optional (Recommended for Production)

**File Storage (Cloudflare R2)**:
```bash
STORAGE_BACKEND=R2
AWS_ACCESS_KEY_ID=<r2-access-key-id>
AWS_SECRET_ACCESS_KEY=<r2-secret-access-key>
AWS_STORAGE_BUCKET_NAME=gofer-documents
AWS_S3_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com
AWS_S3_REGION_NAME=auto
```

**Monitoring (Sentry)**:
```bash
MONITORING_ENABLED=true
SENTRY_DSN=<your-sentry-dsn>
SENTRY_ENVIRONMENT=production
SENTRY_TRACES_SAMPLE_RATE=0.1
```

#### Optional (Alternative Configurations)

**Alternative Email (SMTP)**:
```bash
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=<smtp-username>
EMAIL_HOST_PASSWORD=<smtp-password>
```

**Alternative Storage (AWS S3)**:
```bash
STORAGE_BACKEND=S3
AWS_ACCESS_KEY_ID=<aws-access-key>
AWS_SECRET_ACCESS_KEY=<aws-secret-key>
AWS_STORAGE_BUCKET_NAME=gofer-prod-bucket
AWS_S3_REGION_NAME=us-east-1
```

---

### Frontend Environment Variables

**Vercel Environment Variables**:
```bash
NEXT_PUBLIC_API_URL=https://gofere-api-ruth2105.onrender.com/api/v1
API_PROXY_TARGET=https://gofere-api-ruth2105.onrender.com/api/v1
NODE_ENV=production
```

**Configuration Location**: Vercel Dashboard → Project Settings → Environment Variables

---

## Deployment Procedures

### Initial Setup (Already Completed ✅)

The platform is **already deployed and running**. These are the steps that were taken:

1. ✅ GitHub repository created: `ruth2105/Gofer`
2. ✅ Render web service created: `gofere-api-ruth2105`
3. ✅ Render PostgreSQL database created: `gofere-db`
4. ✅ Vercel project created and linked
5. ✅ Environment variables configured
6. ✅ Automatic deployments enabled

---

### Deploying Backend Updates

**Method**: Automatic deployment via Git push

**Steps**:
1. **Make changes locally**
   ```bash
   cd gofer-exam/backend
   # Make your changes
   ```

2. **Test locally**
   ```bash
   python manage.py test
   python manage.py check --deploy
   ```

3. **Commit and push**
   ```bash
   git add .
   git commit -m "Description of changes"
   git push origin master
   ```

4. **Automatic deployment**
   - Render automatically detects the push
   - Builds the new version
   - Runs migrations automatically
   - Performs health check
   - Switches traffic to new version

5. **Monitor deployment**
   - Visit: https://dashboard.render.com/
   - Check deployment logs
   - Verify health check passes
   - Test API endpoints

**Build Command** (automated):
```bash
pip install -r requirements/production.txt && \
python manage.py collectstatic --no-input
```

**Start Command** (automated):
```bash
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
```

---

### Deploying Frontend Updates

**Method**: Automatic deployment via Git push

**Steps**:
1. **Make changes locally**
   ```bash
   cd gofer-exam
   # Make your changes
   ```

2. **Test locally**
   ```bash
   npm run dev
   # Test in browser at localhost:3000
   ```

3. **Commit and push**
   ```bash
   git add .
   git commit -m "Description of changes"
   git push origin master
   ```

4. **Automatic deployment**
   - Vercel automatically detects the push
   - Builds the Next.js application
   - Runs production optimizations
   - Deploys to CDN edge locations
   - Updates live site

5. **Monitor deployment**
   - Visit: https://vercel.com/dashboard
   - Check deployment logs
   - Verify build succeeds
   - Test live site

**Build Command** (automated):
```bash
npm run build
```

---

### Database Migrations

**Running Migrations**:

Migrations run **automatically** during Render deployment. No manual action needed.

**Manual Migration (if needed)**:
1. Access Render Shell:
   - Dashboard → gofere-api-ruth2105 → Shell
   
2. Run migration:
   ```bash
   python manage.py migrate
   ```

3. Verify:
   ```bash
   python manage.py showmigrations
   ```

**Creating New Migrations**:
```bash
# Local development
cd gofer-exam/backend
python manage.py makemigrations
python manage.py migrate
git add apps/*/migrations/
git commit -m "Add migration for [description]"
git push
```

---

## Monitoring & Maintenance

### Health Checks

**Backend Health Endpoint**:
```
GET https://gofere-api-ruth2105.onrender.com/api/v1/health/
```

**Expected Response**:
```json
{
  "status": "healthy",
  "timestamp": "2026-11-02T12:00:00Z",
  "database": "connected",
  "version": "1.0.0"
}
```

**Automated Monitoring**:
- ✅ Render performs health checks every 30 seconds
- ✅ Auto-restart on failure
- ✅ Email alerts on downtime (configure in Render)

---

### Logging

**Backend Logs**:
- **Location**: Render Dashboard → gofere-api-ruth2105 → Logs
- **Retention**: 7 days on free tier
- **Real-time**: Available via dashboard

**Frontend Logs**:
- **Location**: Vercel Dashboard → Deployments → Logs
- **Function Logs**: Available for each request
- **Build Logs**: Available for each deployment

**Django Logging Configuration**:
```python
LOGGING = {
    'version': 1,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
        },
        'apps': {
            'handlers': ['console'],
            'level': 'INFO',
        },
    },
}
```

---

### Database Backups

**Automatic Backups** (Render PostgreSQL):
- ✅ **Daily backups** included
- ✅ **7-day retention** on standard plan
- ✅ **30-day retention** on pro plan
- ✅ **Point-in-time recovery** available

**Manual Backup**:
```bash
# From Render Shell
pg_dump $DATABASE_URL > backup_$(date +%Y%m%d).sql

# Download via Render Dashboard
# Settings → Backups → Download
```

**Restore from Backup**:
```bash
# CAUTION: This will overwrite the database
psql $DATABASE_URL < backup_20261102.sql
```

---

### Performance Monitoring

**Render Metrics** (Free Tier):
- ✅ CPU usage
- ✅ Memory usage
- ✅ Request count
- ✅ Response times
- ✅ Error rates

**Vercel Analytics** (Available):
- ✅ Core Web Vitals
- ✅ Page load times
- ✅ Geographic distribution
- ✅ Device breakdown

**Recommended: Sentry** (Optional):
- Error tracking and reporting
- Performance monitoring
- Release tracking
- User impact analysis

---

## Troubleshooting

### Common Issues & Solutions

#### 1. API Returns 503 Service Unavailable

**Symptoms**:
- Frontend shows "Service unavailable"
- Backend health check fails
- Render dashboard shows service down

**Diagnosis**:
```bash
# Check Render logs
# Dashboard → gofere-api-ruth2105 → Logs

# Common causes:
# - Database connection failed
# - Out of memory
# - Application crash
```

**Solutions**:
1. **Database connection issue**:
   ```bash
   # Verify DATABASE_URL is set correctly
   # Check database is running in Render dashboard
   # Restart web service
   ```

2. **Out of memory**:
   ```bash
   # Upgrade to paid tier for more memory
   # Optimize queries (use select_related, prefetch_related)
   # Add query caching
   ```

3. **Application crash**:
   ```bash
   # Check logs for Python exceptions
   # Verify all environment variables are set
   # Test locally with production settings
   ```

---

#### 2. CORS Errors in Browser

**Symptoms**:
- Browser console shows CORS error
- API requests fail with 403 Forbidden
- "Access-Control-Allow-Origin" error

**Diagnosis**:
```javascript
// Browser console shows:
// Access to XMLHttpRequest at 'https://gofere-api-ruth2105.onrender.com/api/v1/...' 
// from origin 'https://gofergxam.vercel.app' has been blocked by CORS policy
```

**Solutions**:
1. **Verify CORS_ALLOWED_ORIGINS**:
   ```bash
   # In Render environment variables:
   CORS_ALLOWED_ORIGINS=https://gofergxam.vercel.app
   
   # Must match frontend URL exactly (no trailing slash)
   ```

2. **Verify CSRF_TRUSTED_ORIGINS**:
   ```bash
   CSRF_TRUSTED_ORIGINS=https://gofergxam.vercel.app
   ```

3. **Restart backend service** after changing environment variables

---

#### 3. Email Not Sending

**Symptoms**:
- Users not receiving verification emails
- Password reset emails not arriving
- No errors in logs

**Diagnosis**:
```bash
# Check Render logs for email errors
# Check Brevo dashboard for send statistics
# Verify BREVO_API_KEY is set
```

**Solutions**:
1. **Verify Brevo configuration**:
   ```bash
   EMAIL_BACKEND=config.email_backends.brevo.BrevoEmailBackend
   BREVO_API_KEY=<your-valid-api-key>
   GOFER_EMAIL_FROM=noreply@goferexam.com
   ```

2. **Check Brevo sender verification**:
   - Login to https://app.brevo.com
   - Settings → Senders
   - Verify sender email is validated

3. **Check daily limits**:
   - Free tier: 300 emails/day
   - Monitor usage in Brevo dashboard

**Reference**: See `EMAIL_CONFIGURATION_GUIDE.md` for detailed setup

---

#### 4. Database Connection Issues

**Symptoms**:
- 500 errors on all API endpoints
- "Database connection failed" in logs
- Health check shows "unhealthy"

**Diagnosis**:
```bash
# Check database status in Render dashboard
# Verify DATABASE_URL is correct
# Check connection pool exhaustion
```

**Solutions**:
1. **Verify DATABASE_URL**:
   ```bash
   # Should look like:
   # postgresql://user:password@host:5432/database_name
   
   # Check in Render dashboard:
   # Database → Internal Database URL (copy this)
   ```

2. **Restart database** (if necessary):
   - Render Dashboard → gofere-db → Restart

3. **Connection pool settings**:
   ```python
   DATABASES['default']['CONN_MAX_AGE'] = 600  # 10 minutes
   ```

---

#### 5. Frontend Build Fails

**Symptoms**:
- Vercel deployment fails
- Build logs show TypeScript errors
- "Build exceeded timeout" error

**Diagnosis**:
```bash
# Check Vercel deployment logs
# Look for TypeScript errors
# Check for missing dependencies
```

**Solutions**:
1. **TypeScript errors**:
   ```bash
   # Fix locally first
   npm run build
   # Fix all errors before pushing
   ```

2. **Missing dependencies**:
   ```bash
   npm install
   git add package-lock.json
   git commit -m "Update dependencies"
   git push
   ```

3. **Build timeout**:
   - Upgrade Vercel plan for longer build time
   - Optimize build (remove unused dependencies)

---

## Rollback Procedures

### Quick Rollback (Recommended)

**Backend (Render)**:
1. Go to: https://dashboard.render.com/
2. Select: gofere-api-ruth2105
3. Click: "Rollback" button (appears after deployments)
4. Select: Previous successful deployment
5. Click: "Rollback to this version"
6. Wait: ~2-3 minutes for rollback to complete

**Frontend (Vercel)**:
1. Go to: https://vercel.com/dashboard
2. Select: gofer-exam project
3. Go to: Deployments tab
4. Find: Previous successful deployment
5. Click: "Promote to Production"
6. Confirm: Deployment will be live immediately

---

### Git-Based Rollback

**If you need to rollback code changes**:

```bash
# 1. Find the commit to rollback to
git log --oneline

# 2. Create a revert commit
git revert <bad-commit-hash>

# 3. Push the revert
git push origin master

# 4. Automatic redeploy will happen
```

**OR reset to specific commit** (use with caution):
```bash
# 1. Reset to known good commit
git reset --hard <good-commit-hash>

# 2. Force push (WARNING: destructive)
git push origin master --force

# 3. Automatic redeploy will happen
```

---

## Scaling Guidelines

### Current Capacity (Free Tier)

**Render Web Service**:
- **Memory**: 512 MB
- **CPU**: Shared
- **Requests**: Unlimited
- **Bandwidth**: 100 GB/month

**Render PostgreSQL**:
- **Storage**: 1 GB
- **Connections**: 97
- **Backups**: 7 days

**Vercel**:
- **Bandwidth**: 100 GB/month
- **Build Minutes**: 6000/month
- **Serverless Functions**: Unlimited invocations

---

### Scaling Triggers

**When to upgrade Backend**:
- ✅ **Memory usage** consistently > 80%
- ✅ **Response times** > 2 seconds average
- ✅ **Error rate** > 1%
- ✅ **Database connections** exhausted
- ✅ **Storage** > 800 MB used

**When to upgrade Database**:
- ✅ **Storage** > 800 MB (1 GB limit)
- ✅ **Connection pool** exhausted
- ✅ **Query performance** degrading

**When to upgrade Frontend**:
- ✅ **Build time** > 30 minutes
- ✅ **Bandwidth** > 90 GB/month
- ✅ **Function executions** timing out

---

### Upgrade Paths

**Render Web Service Upgrade**:
- **Starter ($7/month)**: 512 MB RAM, 0.5 CPU
- **Standard ($25/month)**: 2 GB RAM, 1 CPU
- **Pro ($85/month)**: 4 GB RAM, 2 CPU

**Render PostgreSQL Upgrade**:
- **Starter ($7/month)**: 1 GB storage, 97 connections
- **Standard ($20/month)**: 10 GB storage, 97 connections
- **Pro ($90/month)**: 100 GB storage, 100 connections

**Vercel Upgrade**:
- **Pro ($20/month per user)**: 1 TB bandwidth, priority support
- **Enterprise (custom)**: Unlimited everything, SLA

---

### Optimization Before Scaling

**Backend Optimizations**:
1. **Database query optimization**:
   ```python
   # Use select_related for ForeignKey
   scholarships = Scholarship.objects.select_related('country_reference')
   
   # Use prefetch_related for ManyToMany
   profiles = StudentProfile.objects.prefetch_related('education_history')
   ```

2. **Add caching**:
   ```python
   # Redis or Memcached
   CACHES = {
       'default': {
           'BACKEND': 'django.core.cache.backends.redis.RedisCache',
           'LOCATION': 'redis://....',
       }
   }
   ```

3. **Enable Gunicorn workers**:
   ```bash
   # Update start command in render.yaml:
   gunicorn config.wsgi:application \
       --bind 0.0.0.0:$PORT \
       --workers 2 \
       --threads 2
   ```

**Frontend Optimizations**:
1. **Image optimization**: Use Next.js Image component
2. **Code splitting**: Dynamic imports for large components
3. **API caching**: SWR or React Query for data fetching

---

## Security Checklist

### Pre-Deployment Security ✅

- [x] SECRET_KEY is strong (50+ characters)
- [x] DEBUG=False in production
- [x] ALLOWED_HOSTS configured correctly
- [x] HTTPS enforced (HSTS enabled)
- [x] CSRF protection enabled
- [x] CORS configured correctly
- [x] Database uses SSL connection
- [x] Sensitive data in environment variables
- [x] No secrets in Git repository
- [x] Email sender domain verified
- [x] File uploads validated
- [x] Rate limiting configured

**Security Score**: 10/10 ✅ (from Security Audit Report)

---

## Production Checklist

### Before Going Live

**Infrastructure** ✅:
- [x] Frontend deployed on Vercel
- [x] Backend deployed on Render
- [x] Database created and configured
- [x] Domain configured (if custom domain)
- [x] SSL certificates active
- [x] DNS records correct

**Configuration** ✅:
- [x] All environment variables set
- [x] Email provider configured (Brevo)
- [x] File storage configured (Local/R2)
- [x] CORS/CSRF configured
- [x] Frontend URL set correctly
- [x] Backend URL set correctly

**Testing** ✅:
- [x] Health checks passing
- [x] API endpoints responding
- [x] Frontend loading correctly
- [x] User registration working
- [x] Email delivery working
- [x] File upload working
- [x] Database connections stable

**Documentation** ✅:
- [x] Deployment guide created
- [x] Environment variables documented
- [x] Troubleshooting guide available
- [x] Rollback procedures documented
- [x] Contact information updated

**Monitoring** ⚠️ (Optional):
- [ ] Sentry configured (recommended)
- [x] Render health checks enabled
- [x] Vercel analytics available
- [ ] Custom alerts configured (optional)
- [ ] On-call rotation (optional)

---

## Support & Maintenance

### Regular Maintenance Tasks

**Daily**:
- Monitor health check status
- Review error logs (if Sentry enabled)
- Check email delivery metrics

**Weekly**:
- Review deployment logs
- Check database storage usage
- Monitor bandwidth usage
- Review security audit logs

**Monthly**:
- Update dependencies (security patches)
- Review performance metrics
- Optimize slow queries
- Clean up old data (if needed)

**Quarterly**:
- Security audit
- Performance testing
- Capacity planning
- Backup verification

---

### Getting Help

**Platform Support**:
- **Render**: https://render.com/docs/support
- **Vercel**: https://vercel.com/support
- **Brevo**: https://help.brevo.com

**Documentation**:
- Django: https://docs.djangoproject.com/
- Next.js: https://nextjs.org/docs
- DRF: https://www.django-rest-framework.org/

**Community**:
- Django Forum: https://forum.djangoproject.com/
- Next.js Discussions: https://github.com/vercel/next.js/discussions

---

## Related Documentation

For more detailed information, refer to:

1. **EMAIL_CONFIGURATION_GUIDE.md** - Email setup and troubleshooting
2. **SECURITY_AUDIT_REPORT.md** - Security assessment and best practices
3. **BACKEND_TEST_SUITE_REPORT.md** - Testing and quality metrics
4. **FRONTEND_VERIFICATION_REPORT.md** - Frontend architecture and integration
5. **STUDENT_JOURNEY_TEST_REPORT.md** - User workflow testing
6. **ADMIN_CONSULTANT_WORKFLOW_REPORT.md** - Admin and consultant features

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-11-02 | Initial production deployment guide |

---

## Contact Information

**Repository**: https://github.com/ruth2105/Gofer  
**Branch**: master  
**Owner**: ruth2105

---

**Last Updated**: November 2, 2026  
**Next Review**: February 2, 2027 (3 months)

---

## Quick Reference Commands

```bash
# Backend - Local Testing
cd gofer-exam/backend
python manage.py test
python manage.py check --deploy
python manage.py migrate

# Frontend - Local Testing
cd gofer-exam
npm run dev
npm run build
npm run lint

# Git Deployment
git add .
git commit -m "Description"
git push origin master

# Database Backup (Render Shell)
pg_dump $DATABASE_URL > backup.sql

# View Logs
# Render: Dashboard → Service → Logs
# Vercel: Dashboard → Deployment → Functions
```

---

**END OF DOCUMENT**
