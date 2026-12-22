import assert from 'node:assert/strict';
import test from 'node:test';

const axios = (await import('axios')).default;
const previousAdapter = axios.defaults.adapter;
const requests = [];

axios.defaults.adapter = async (config) => {
  requests.push(config);
  const data = String(config.url).includes('/auth/csrf/')
    ? { csrfToken: 'local-test-csrf-token' }
    : { id: 'local-scholarship' };
  return {
    data,
    status: 200,
    statusText: 'OK',
    headers: {},
    config,
  };
};

const { api } = await import('./client.ts');

test('scholarship evidence replacement uses its protected admin endpoint', async () => {
  try {
    await api.admin.replaceScholarshipEvidence(
      'local-scholarship',
      'https://provider.example.org/updated-award/',
    );
  } finally {
    axios.defaults.adapter = previousAdapter;
  }

  const request = requests.find((item) => (
    item.url === '/scholarships/admin/local-scholarship/replace-evidence/'
  ));
  assert.ok(request);
  assert.equal(request.method, 'post');
  assert.deepEqual(JSON.parse(request.data), {
    source_url: 'https://provider.example.org/updated-award/',
  });
  assert.ok(request.headers.get('X-CSRFToken'));
});
