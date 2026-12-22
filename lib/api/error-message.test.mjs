import assert from 'node:assert/strict';
import test from 'node:test';
import axios from 'axios';
import { getApiErrorMessage } from './error-message.mjs';

function apiError(status, data, code) {
  return new axios.AxiosError(
    'Request failed',
    code,
    undefined,
    undefined,
    { status, data },
  );
}

test('shows field-level validation details from the Django error envelope', () => {
  const error = apiError(400, {
    error: "{'email': [ErrorDetail(string='Enter a valid email address.', code='invalid')]}",
    status_code: 400,
    details: {
      email: ['Enter a valid email address.'],
    },
  });

  assert.equal(
    getApiErrorMessage(error, 'Registration failed.'),
    'Enter a valid email address.',
  );
});

test('preserves the registration partial-success message returned with 503', () => {
  const error = apiError(503, {
    error: 'Your account was created, but the email provider could not accept the verification message.',
    status_code: 503,
  });

  assert.equal(
    getApiErrorMessage(error, 'Registration failed.'),
    'Your account was created, but the email provider could not accept the verification message.',
  );
});

test('keeps unexpected server errors generic', () => {
  const error = apiError(500, {
    error: 'An internal database error',
    status_code: 500,
    details: { connection: 'private server detail' },
  });

  assert.equal(
    getApiErrorMessage(error, 'Request failed.'),
    'The service is temporarily unavailable. Please try again later.',
  );
});

test('uses the specific message supplied by the backend when present', () => {
  const error = apiError(403, {
    error: 'Please verify your email before signing in.',
    status_code: 403,
  });

  assert.equal(
    getApiErrorMessage(error, 'Sign in failed.'),
    'Please verify your email before signing in.',
  );
});
