import assert from 'node:assert/strict';
import test from 'node:test';

const previousApiProxyTarget = process.env.API_PROXY_TARGET;
process.env.API_PROXY_TARGET = 'http://backend.test/api/v1';

const { proxyBackendApiRequest } = await import('../../_lib/backend-proxy.ts');

if (previousApiProxyTarget === undefined) {
  delete process.env.API_PROXY_TARGET;
} else {
  process.env.API_PROXY_TARGET = previousApiProxyTarget;
}

test('scholarship admin collection requests are forwarded to Django', async () => {
  const originalFetch = globalThis.fetch;
  const upstreamRequests = [];

  globalThis.fetch = async (url, options) => {
    upstreamRequests.push({ url: String(url), options });
    return Response.json({ count: 0, results: [] });
  };

  try {
    const request = new Request(
      'http://localhost/api/v1/scholarships/admin/?page=2',
      { headers: { cookie: 'test-session=local-only' } },
    );
    const response = await proxyBackendApiRequest(
      request,
      '/scholarships/admin/',
    );

    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), { count: 0, results: [] });
    assert.equal(upstreamRequests.length, 1);
    assert.equal(
      upstreamRequests[0].url,
      'http://backend.test/api/v1/scholarships/admin/?page=2',
    );
    assert.equal(
      upstreamRequests[0].options.headers.get('cookie'),
      'test-session=local-only',
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});
