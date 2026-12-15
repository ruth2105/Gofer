'use client';

import { FormEvent, useEffect, useState } from 'react';
import axios from 'axios';
import { CheckCircle2, CircleAlert } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { api, UserApiRecord } from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';

function VerificationStatus({ verified }: { verified: boolean }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${
      verified ? 'bg-green-100 text-green-800' : 'bg-amber-100 text-amber-900'
    }`}>
      {verified ? <CheckCircle2 size={14} /> : <CircleAlert size={14} />}
      {verified ? 'Verified' : 'Not verified'}
    </span>
  );
}

export function AccountVerificationPanel() {
  const [user, setUser] = useState<UserApiRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [emailBusy, setEmailBusy] = useState(false);
  const [phoneBusy, setPhoneBusy] = useState(false);
  const [codeBusy, setCodeBusy] = useState(false);
  const [phoneNumber, setPhoneNumber] = useState('');
  const [code, setCode] = useState('');
  const [codeRequested, setCodeRequested] = useState(false);
  const [emailCooldown, setEmailCooldown] = useState(0);
  const [phoneCooldown, setPhoneCooldown] = useState(0);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    api.auth.getCurrentUser()
      .then((currentUser) => {
        setUser(currentUser);
        setPhoneNumber(currentUser.phone_number);
      })
      .catch((requestError: unknown) => {
        setError(getApiErrorMessage(requestError, 'Verification status could not be loaded.'));
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (emailCooldown <= 0 && phoneCooldown <= 0) return;
    const timer = window.setTimeout(() => {
      setEmailCooldown((current) => Math.max(0, current - 1));
      setPhoneCooldown((current) => Math.max(0, current - 1));
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [emailCooldown, phoneCooldown]);

  const resendEmail = async () => {
    if (!user) return;
    setEmailBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await api.auth.resendVerificationEmail(user.email);
      setEmailCooldown(result.cooldown_seconds);
      setNotice(result.message);
    } catch (requestError: unknown) {
      if (axios.isAxiosError(requestError) && requestError.response?.status === 429) {
        setEmailCooldown(60);
      }
      setError(getApiErrorMessage(requestError, 'The verification email could not be requested.'));
    } finally {
      setEmailBusy(false);
    }
  };

  const requestPhoneCode = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPhoneBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await api.auth.sendPhoneVerificationCode(phoneNumber.trim());
      setPhoneNumber(result.phone_number);
      if (result.status === 'already_verified') {
        setUser((current) => current ? { ...current, phone_verified: true } : current);
        setCodeRequested(false);
        setNotice('This phone number is already verified.');
      } else {
        setCodeRequested(true);
        setCode('');
        setPhoneCooldown(result.resend_cooldown_seconds ?? 60);
        setNotice('SMS request accepted by the provider. Delivery is not confirmed; enter the code if it arrives.');
      }
    } catch (requestError: unknown) {
      if (axios.isAxiosError(requestError) && requestError.response?.status === 429) {
        const retryAfter = requestError.response.data?.retry_after_seconds;
        setPhoneCooldown(typeof retryAfter === 'number' ? retryAfter : 60);
      }
      setError(getApiErrorMessage(requestError, 'A verification code could not be requested.'));
    } finally {
      setPhoneBusy(false);
    }
  };

  const verifyPhoneCode = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setCodeBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await api.auth.verifyPhoneVerificationCode(code);
      setUser((current) => current ? { ...current, phone_verified: result.phone_verified } : current);
      setCodeRequested(false);
      setCode('');
      setNotice(result.message);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'The code could not be verified.'));
    } finally {
      setCodeBusy(false);
    }
  };

  if (loading) {
    return (
      <Card>
        <CardContent className="py-6 text-sm text-gray-600">
          <p role="status">Loading verification status…</p>
        </CardContent>
      </Card>
    );
  }

  if (!user) {
    return error
      ? <p className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800" role="alert">{error}</p>
      : null;
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Account verification</CardTitle>
        <CardDescription>
          Verify your email and Ethiopian mobile number. Phone verification does not change sign-in requirements.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        <section className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-medium text-gray-900">Email</p>
            <p className="text-sm text-gray-600">{user.email}</p>
          </div>
          <VerificationStatus verified={user.is_verified} />
          {!user.is_verified && (
            <Button
              type="button"
              variant="outline"
              isLoading={emailBusy}
              disabled={emailBusy || emailCooldown > 0}
              onClick={resendEmail}
            >
              {emailCooldown > 0 ? `Resend available in ${emailCooldown}s` : 'Resend verification email'}
            </Button>
          )}
        </section>

        <section className="border-t border-gray-200 pt-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-medium text-gray-900">Phone</p>
              <p className="text-sm text-gray-600">{user.phone_number || 'No number saved'}</p>
            </div>
            <VerificationStatus verified={user.phone_verified} />
          </div>

          {!user.phone_verified && (
            <form onSubmit={requestPhoneCode} className="space-y-3">
              <Input
                label="Ethiopian mobile number"
                type="tel"
                autoComplete="tel"
                value={phoneNumber}
                onChange={(event) => setPhoneNumber(event.target.value)}
                placeholder="+251912345678"
                pattern="(\+251|251|0)?[79][0-9\s().-]{8}"
                maxLength={20}
                required
              />
              <p className="text-xs text-gray-500">
                Use an Ethiopian mobile number, such as +251912345678. A new request replaces the previous code.
              </p>
              <Button
                type="submit"
                variant="outline"
                isLoading={phoneBusy}
                disabled={phoneBusy || phoneCooldown > 0}
              >
                {phoneCooldown > 0 ? `Resend available in ${phoneCooldown}s` : codeRequested ? 'Resend code' : 'Send verification code'}
              </Button>
            </form>
          )}

          {!user.phone_verified && codeRequested && (
            <form onSubmit={verifyPhoneCode} className="mt-4 space-y-3">
              <Input
                label="Six-digit verification code"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                value={code}
                onChange={(event) => setCode(event.target.value.replace(/\D/g, '').slice(0, 6))}
                pattern="[0-9]{6}"
                minLength={6}
                maxLength={6}
                required
              />
              <p className="text-xs text-gray-500">The code expires after five minutes and can only be used once.</p>
              <Button type="submit" isLoading={codeBusy} disabled={codeBusy || code.length !== 6}>
                Verify phone
              </Button>
            </form>
          )}
        </section>

        {notice && <p className="rounded-lg bg-blue-50 p-3 text-sm text-blue-900" role="status">{notice}</p>}
        {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-800" role="alert">{error}</p>}
      </CardContent>
    </Card>
  );
}
