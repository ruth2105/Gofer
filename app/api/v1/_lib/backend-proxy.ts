const configuredApiProxyTarget = (
  process.env.API_PROXY_TARGET
  || process.env.NEXT_PUBLIC_API_URL
  || 'http://localhost:8000/api/v1'
).replace(/\/+$/, '');

export async function proxyBackendApiRequest(
  request: Request,
  backendPath: string,
) {
  const incomingUrl = new URL(request.url);
  const backendUrl = new URL(
    `${configuredApiProxyTarget}${backendPath}`,
  );
  backendUrl.search = incomingUrl.search;

  const headers = new Headers();
  for (const name of [
    'accept',
    'authorization',
    'content-type',
    'cookie',
    'origin',
    'referer',
    'x-csrftoken',
    'x-requested-with',
  ]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  const method = request.method.toUpperCase();
  const response = await fetch(backendUrl, {
    method,
    headers,
    body: method === 'GET' || method === 'HEAD'
      ? undefined
      : await request.arrayBuffer(),
    cache: 'no-store',
  });

  const responseHeaders = new Headers();
  for (const name of ['cache-control', 'content-type', 'vary']) {
    const value = response.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }

  return new Response(response.body, {
    status: response.status,
    headers: responseHeaders,
  });
}
