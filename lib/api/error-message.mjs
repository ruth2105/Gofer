function isAxiosError(error) {
  return typeof error === 'object'
    && error !== null
    && 'isAxiosError' in error
    && error.isAxiosError === true;
}

function firstMessage(value) {
  if (typeof value === 'string') return value;
  if (Array.isArray(value)) {
    for (const item of value) {
      const message = firstMessage(item);
      if (message) return message;
    }
    return '';
  }
  if (value && typeof value === 'object') {
    for (const item of Object.values(value)) {
      const message = firstMessage(item);
      if (message) return message;
    }
  }
  return '';
}

export function getApiErrorMessage(error, fallback) {
  if (error instanceof Error && !isAxiosError(error)) {
    return error.message || fallback;
  }
  if (!isAxiosError(error)) return fallback;

  if (error.code === 'ECONNABORTED') {
    return 'The service took too long to respond. Please try again.';
  }

  if (!error.response) {
    return 'The service could not be reached. Check your connection and try again.';
  }

  const { status, data } = error.response;
  if (status === 404) {
    return `${fallback} The requested API route or record was not found.`;
  }

  if (
    status === 503
    && data
    && typeof data === 'object'
    && typeof data.error === 'string'
    && data.error !== 'An error occurred'
  ) {
    return data.error;
  }

  if (status >= 500) {
    return 'The service is temporarily unavailable. Please try again later.';
  }

  if (typeof data === 'string') return data;
  if (!data || typeof data !== 'object') return fallback;

  const detailsMessage = firstMessage(data.details);
  if (
    detailsMessage
    && (
      data.error === 'An error occurred'
      || (typeof data.error === 'string' && /^[{[]/.test(data.error.trim()))
    )
  ) {
    return detailsMessage;
  }

  if (typeof data.error === 'string' && data.error !== 'An error occurred') {
    return data.error;
  }

  if (detailsMessage) return detailsMessage;

  for (const [key, value] of Object.entries(data)) {
    if (key === 'error' || key === 'status_code' || key === 'details') continue;
    const message = firstMessage(value);
    if (message) return message;
  }

  return fallback;
}
