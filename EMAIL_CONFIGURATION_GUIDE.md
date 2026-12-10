# GOFER EXAM Email Configuration Guide

## Overview

GOFER EXAM uses email for critical account operations:
- ✉️ **Email verification** after registration
- 🔑 **Password reset** requests
- 📧 **Account notifications** (future)

## Current Status

### ✅ Local Development (Working)
- **Backend**: Django console email backend
- **Status**: Verification emails print to Django terminal
- **Testing**: All 5 email verification tests passing
- **Templates**: HTML and plain-text versions created

### ⏳ Production (Needs Configuration)
- **Backend**: Brevo API integration ready
- **Status**: Requires Brevo API key setup
- **Alternative**: Standard SMTP also supported

---

## Production Email Setup Options

You have **two production email options**:

### Option 1: Brevo (Recommended) ⭐

**Why Brevo:**
- ✅ Free tier: 300 emails/day
- ✅ No credit card required for free tier
- ✅ Excellent deliverability
- ✅ Simple API integration (already implemented)
- ✅ Transactional email focused
- ✅ Real-time delivery tracking

**Setup Steps:**

1. **Create Brevo Account**
   - Visit: https://app.brevo.com/account/register
   - Sign up with your email
   - Verify your Brevo account

2. **Verify Sender Email**
   - Go to: Senders & IP → Senders
   - Add your sender email (e.g., noreply@goferexam.com)
   - Complete email verification
   - **Important**: This MUST be a real email you control

3. **Get API Key**
   - Go to: https://app.brevo.com/settings/keys/api
   - Click "Generate a new API key"
   - Name it: "GOFER EXAM Production"
   - Copy the API key (you'll only see it once!)

4. **Configure Environment Variables**

   Add these to your production environment:

   ```bash
   # Brevo Email Configuration
   EMAIL_BACKEND=config.email_backends.brevo.BrevoEmailBackend
   BREVO_API_KEY=your_brevo_api_key_here
   GOFER_EMAIL_FROM=noreply@goferexam.com
   EMAIL_TIMEOUT=10
   
   # Frontend URL (for email links)
   GOFER_FRONTEND_URL=https://gofergxam.vercel.app
   
   # Token Settings (optional - defaults shown)
   EMAIL_VERIFICATION_TOKEN_TTL_MINUTES=60
   EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS=60
   ```

5. **Test in Production**
   - Register a test account
   - Check Brevo dashboard for delivery status
   - Verify email arrives in inbox

---

### Option 2: Standard SMTP

If you prefer using Gmail, Outlook, SendGrid, or another SMTP provider:

**Gmail Example** (requires App Password):

```bash
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your_app_password_here
GOFER_EMAIL_FROM=your-email@gmail.com
EMAIL_TIMEOUT=10
GOFER_FRONTEND_URL=https://gofergxam.vercel.app
```

**To get Gmail App Password:**
1. Enable 2-Factor Authentication on your Google account
2. Visit: https://myaccount.google.com/apppasswords
3. Generate app password for "Mail"
4. Use that 16-character password (not your Gmail password)

**SendGrid Example:**

```bash
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.sendgrid.net
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=apikey
EMAIL_HOST_PASSWORD=your_sendgrid_api_key
GOFER_EMAIL_FROM=noreply@goferexam.com
EMAIL_TIMEOUT=10
GOFER_FRONTEND_URL=https://gofergxam.vercel.app
```

---

## Environment Variable Reference

### Required for Production

| Variable | Description | Example |
|----------|-------------|---------|
| `EMAIL_BACKEND` | Email delivery method | `config.email_backends.brevo.BrevoEmailBackend` |
| `GOFER_EMAIL_FROM` | Sender email address | `noreply@goferexam.com` |
| `GOFER_FRONTEND_URL` | Frontend URL for links | `https://gofergxam.vercel.app` |

### Brevo-Specific

| Variable | Description | Example |
|----------|-------------|---------|
| `BREVO_API_KEY` | Brevo API key | `xkeysib-abc123...` |

### SMTP-Specific

| Variable | Description | Example |
|----------|-------------|---------|
| `EMAIL_HOST` | SMTP server hostname | `smtp.gmail.com` |
| `EMAIL_PORT` | SMTP server port | `587` |
| `EMAIL_USE_TLS` | Use TLS encryption | `True` |
| `EMAIL_USE_SSL` | Use SSL encryption | `False` |
| `EMAIL_HOST_USER` | SMTP username | `your-email@gmail.com` |
| `EMAIL_HOST_PASSWORD` | SMTP password/key | `app_password_here` |

### Optional Settings

| Variable | Description | Default |
|----------|-------------|---------|
| `EMAIL_TIMEOUT` | Connection timeout (seconds) | `10` |
| `EMAIL_VERIFICATION_TOKEN_TTL_MINUTES` | Token expiry time | `60` |
| `EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS` | Resend cooldown | `60` |

---

## Render Deployment Configuration

### How to Add Environment Variables on Render

1. **Go to Render Dashboard**
   - Visit: https://dashboard.render.com/
   - Select service: `gofere-api-ruth2105`

2. **Navigate to Environment Tab**
   - Click "Environment" in the left sidebar

3. **Add Secret Variables**
   - Click "Add Environment Variable"
   - **For Brevo:**
     ```
     Key: BREVO_API_KEY
     Value: [paste your API key]
     ```
   - **Mark as secret** (hides value in UI)

4. **Add Non-Secret Variables**
   ```
   EMAIL_BACKEND=config.email_backends.brevo.BrevoEmailBackend
   GOFER_EMAIL_FROM=noreply@goferexam.com
   GOFER_FRONTEND_URL=https://gofergxam.vercel.app
   ```

5. **Save and Deploy**
   - Render will automatically redeploy with new settings

---

## Vercel Frontend Configuration

The frontend needs to know the production backend URL:

**Add to Vercel Environment Variables:**

```
NEXT_PUBLIC_API_URL=https://gofere-api-ruth2105.onrender.com
```

This ensures email verification links and password reset links point to the correct frontend.

---

## Email Templates

### Created Templates

✅ **Email Verification**
- `backend/templates/accounts/email_verification.html` (HTML version)
- `backend/templates/accounts/email_verification.txt` (Plain text)
- Features: Branding, mobile-responsive, security notes

✅ **Password Reset**
- `backend/templates/accounts/password_reset.html` (HTML version)
- `backend/templates/accounts/password_reset.txt` (Plain text)
- Features: Expiry notice, security tips

### Template Customization

To customize email templates:

1. Edit HTML templates in `backend/templates/accounts/`
2. Keep the template variables: `{{ first_name }}`, `{{ verification_url }}`, etc.
3. Update branding colors, logo, messaging
4. Test with local console backend first

---

## Security Best Practices

### ✅ Already Implemented

- **Hashed Tokens**: Verification tokens are SHA-256 hashed in database
- **Single-Use Tokens**: Tokens marked as used after verification
- **Expiry**: Tokens expire after 60 minutes (configurable)
- **Rate Limiting**: Registration, verification, and resend endpoints throttled
- **Account Enumeration Protection**: Resend endpoint doesn't reveal if email exists
- **HttpOnly Cookies**: Session tokens stored securely
- **CSRF Protection**: All POST endpoints protected

### 🔒 Deployment Security Checklist

- [ ] Never commit API keys or passwords to Git
- [ ] Use Render's secret environment variables for `BREVO_API_KEY`
- [ ] Use Render's secret variables for `EMAIL_HOST_PASSWORD` (if SMTP)
- [ ] Verify `GOFER_EMAIL_FROM` is a verified sender in Brevo
- [ ] Set `EMAIL_BACKEND` correctly in production
- [ ] Set `GOFER_FRONTEND_URL` to actual production domain
- [ ] Test email delivery in production before launch

---

## Testing Email Delivery

### Local Testing (Console Backend)

```bash
# Start Django server
cd backend
python manage.py runserver

# In another terminal, watch Django output for emails
# Registration emails will print to console
```

### Production Testing (After Configuration)

```bash
# Method 1: Via Production API
curl -X POST https://gofere-api-ruth2105.onrender.com/api/v1/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "first_name": "Test",
    "last_name": "User",
    "phone_number": "+1234567890",
    "password": "SecurePass123!",
    "password2": "SecurePass123!"
  }'

# Check response - should indicate email was sent
# Check your inbox for verification email
```

```python
# Method 2: Via Django Shell on Render
python manage.py shell

from apps.accounts.models import User
from apps.accounts.email_verification import send_verification_email

# Create test user
user = User.objects.create_user(
    email='test@example.com',
    password='testpass123',
    first_name='Test',
    last_name='User',
    role='STUDENT'
)

# Send verification email
send_verification_email(user)
# Check inbox for email
```

### Brevo Dashboard Monitoring

After setup, monitor email delivery:
1. Go to: https://app.brevo.com/
2. Navigate to: Transactional → Statistics
3. View: Sent, delivered, bounced, failed emails
4. Click on individual emails to see delivery details

---

## Troubleshooting

### "Email backend not configured"

**Problem**: `ImproperlyConfigured` exception

**Solutions**:
- Verify `EMAIL_BACKEND` is set in environment
- For Brevo: Check `BREVO_API_KEY` is set
- For SMTP: Check all SMTP variables are set

### "Email provider could not accept message"

**Problem**: HTTP 503 response from registration

**Solutions**:
- **Brevo**: Verify API key is valid
- **Brevo**: Check sender email is verified
- **Brevo**: Ensure you haven't exceeded free tier limits
- **SMTP**: Verify credentials are correct
- **SMTP**: Check port and TLS settings

### Emails not arriving in inbox

**Check**:
1. **Spam folder**: Verification emails may be marked as spam
2. **Brevo dashboard**: Check if email was sent successfully
3. **Sender verification**: Ensure sender email is verified in Brevo
4. **Domain reputation**: New domains may have deliverability issues
5. **Email content**: Check templates don't trigger spam filters

### "Invalid HTTP_HOST header"

**Problem**: ALLOWED_HOSTS restriction

**Solution**: Add your domain to `ALLOWED_HOSTS` in Render:
```
ALLOWED_HOSTS=gofere-api-ruth2105.onrender.com
```

---

## Production Deployment Checklist

Before deploying to production:

- [ ] **Choose email provider** (Brevo or SMTP)
- [ ] **Create email account** for GOFER EXAM
- [ ] **Get API key or SMTP credentials**
- [ ] **Verify sender email** in provider dashboard
- [ ] **Add environment variables** to Render
- [ ] **Set correct frontend URL** in `GOFER_FRONTEND_URL`
- [ ] **Deploy and test** registration flow
- [ ] **Monitor email delivery** in provider dashboard
- [ ] **Test from multiple email providers** (Gmail, Outlook, etc.)

---

## Support

If you encounter issues:

1. **Check Django logs** on Render (Logs tab)
2. **Check Brevo dashboard** for delivery status
3. **Verify environment variables** are set correctly
4. **Test with console backend** locally first
5. **Review security settings** in email provider

---

## Summary

✅ **Local Development**: Working perfectly with console backend
✅ **Email Templates**: Professional HTML and text versions created
✅ **Security**: Token hashing, expiry, rate limiting implemented
✅ **Brevo Integration**: Backend code ready
✅ **Testing**: 5/5 verification tests passing

🔧 **Required from You**:
1. Create Brevo account (free)
2. Verify sender email
3. Get API key
4. Add `BREVO_API_KEY` to Render environment
5. Test in production

**Estimated setup time**: 10-15 minutes
