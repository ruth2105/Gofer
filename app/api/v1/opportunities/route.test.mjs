import assert from 'node:assert/strict';
import test from 'node:test';

const previousApiProxyTarget = process.env.API_PROXY_TARGET;
process.env.API_PROXY_TARGET = 'http://backend.test/api/v1';

const { GET: getCollection } = await import('./route.ts');
const { GET: getDetail } = await import('./[slug]/route.ts');

if (previousApiProxyTarget === undefined) {
  delete process.env.API_PROXY_TARGET;
} else {
  process.env.API_PROXY_TARGET = previousApiProxyTarget;
}

const catalogueUrl = 'https://www.eacea.ec.europa.eu/scholarships/erasmus-mundus-catalogue_en';

function rssItem(title, link, id = catalogueUrl) {
  return `<item><title>${title}</title><link>${link}</link><id>${id}</id><pubDate>Tue, 01 Dec 2026 00:00:00 GMT</pubDate></item>`;
}

function record(overrides = {}) {
  return {
    id: 'django-1',
    title: 'Research Fellowship',
    slug: 'research-fellowship',
    short_description: 'Official research funding.',
    description: 'A verified research opportunity.',
    organization: 'Research Institute',
    country: 'Ethiopia',
    location: '',
    category: 'FELLOWSHIP',
    level: 'GRADUATE',
    eligibility: ['Graduate students'],
    eligibility_scope: 'ETHIOPIA_AND_OTHERS',
    eligible_nationalities: ['ET'],
    excluded_nationalities: [],
    eligibility_notes: '',
    benefits: ['Stipend'],
    documents_required: ['CV'],
    required_skills: [],
    employment_type: 'UNKNOWN',
    work_mode: 'UNKNOWN',
    compensation_status: 'UNKNOWN',
    compensation_amount: null,
    compensation_currency: '',
    compensation_period: '',
    duration: '',
    experience_requirement: '',
    minimum_experience_years: null,
    verified_sources: [{
      url: 'https://research.example.org/fellowship/',
      organization: 'Research Institute',
      verified_at: '2026-12-01T00:00:00Z',
      verified_by: 'Gofer Scholar administrator',
    }],
    application_deadline: '2027-01-15',
    application_url: 'https://research.example.org/fellowship/apply/',
    official_website: 'https://research.example.org/fellowship/',
    status: 'OPEN',
    is_published: true,
    is_featured: false,
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
    ...overrides,
  };
}

function mockFetch({ djangoRecords = [], items = [], detailStatus = 200 } = {}) {
  const originalFetch = globalThis.fetch;
  const upstreamRequests = [];
  globalThis.fetch = async (input, options = {}) => {
    const url = new URL(String(input));
    upstreamRequests.push({ url, options });
    if (url.hostname === 'backend.test') {
      if (url.pathname.endsWith('/opportunities/')) {
        return Response.json({
          count: djangoRecords.length,
          next: null,
          previous: null,
          results: djangoRecords,
        });
      }
      if (url.pathname.includes('/opportunities/')) {
        return detailStatus === 404
          ? Response.json({ detail: 'Not found.' }, { status: 404 })
          : Response.json(djangoRecords[0], { status: detailStatus });
      }
    }
    if (url.hostname === 'www.eacea.ec.europa.eu') {
      return new Response(
        `<rss><channel>${items.join('')}</channel></rss>`,
        { status: 200, headers: { 'content-type': 'application/rss+xml' } },
      );
    }
    throw new Error(`Unexpected outbound request to ${url.hostname}.`);
  };
  return {
    upstreamRequests,
    restore() {
      globalThis.fetch = originalFetch;
    },
  };
}

test('public feed merges Django listings with EACEA and removes exact duplicates', async () => {
  const published = record();
  const fetchState = mockFetch({
    djangoRecords: [published],
    items: [
      rssItem('Research Fellowship', published.application_url),
      rssItem('Erasmus Research Programme', 'https://erasmus.example.org/apply/'),
    ],
  });

  try {
    const response = await getCollection(new Request(
      'http://localhost/api/v1/opportunities/?search=research',
      { headers: { cookie: 'admin-session=must-not-be-forwarded', authorization: 'Bearer test' } },
    ));
    const body = await response.json();

    assert.equal(response.status, 200);
    assert.equal(body.count, 2);
    assert.deepEqual(
      body.results.map((item) => item.listing_type),
      ['OPPORTUNITY', 'CATALOGUE_REFERENCE'],
    );
    assert.equal(body.results[0].application_url, published.application_url);
    assert.equal(body.results[1].organization, 'European Education and Culture Executive Agency (EACEA)');
    assert.equal(body.results[1].application_url, 'https://erasmus.example.org/apply/');
    assert.deepEqual(body.source_status, { django: 'available', eacea: 'available' });
    assert.ok(fetchState.upstreamRequests
      .filter(({ url }) => url.hostname === 'backend.test')
      .every(({ options }) => (
      !new Headers(options.headers).has('cookie')
      && !new Headers(options.headers).has('authorization')
    )));
  } finally {
    fetchState.restore();
  }
});

test('combined feed filters and paginates the merged source set', async () => {
  const items = Array.from({ length: 21 }, (_, index) => rssItem(
    `Erasmus Programme ${String(index + 1).padStart(2, '0')}`,
    `https://program-${index + 1}.example.org/apply/`,
  ));
  const fetchState = mockFetch({ items });

  try {
    const first = await getCollection(new Request(
      'http://localhost/api/v1/opportunities/?category=EXCHANGE&page=1',
    ));
    const firstBody = await first.json();
    assert.equal(firstBody.count, 21);
    assert.equal(firstBody.results.length, 20);
    assert.equal(firstBody.results[0].listing_type, 'CATALOGUE_REFERENCE');
    assert.equal(firstBody.next, '/api/v1/opportunities/?category=EXCHANGE&page=2');

    const second = await getCollection(new Request(
      new URL(firstBody.next, 'http://localhost'),
    ));
    const secondBody = await second.json();
    assert.equal(secondBody.count, 21);
    assert.equal(secondBody.results.length, 1);
    assert.equal(secondBody.previous, '/api/v1/opportunities/?category=EXCHANGE&page=1');

    const filtered = await getCollection(new Request(
      'http://localhost/api/v1/opportunities/?category=JOB',
    ));
    assert.equal((await filtered.json()).count, 0);
  } finally {
    fetchState.restore();
  }
});

test('detail route serves Django first and falls back to the official catalogue', async () => {
  const djangoRecord = record();
  const fetchState = mockFetch({ djangoRecords: [djangoRecord] });

  try {
    const djangoResponse = await getDetail(
      new Request('http://localhost/api/v1/opportunities/research-fellowship/'),
      { params: Promise.resolve({ slug: djangoRecord.slug }) },
    );
    const djangoBody = await djangoResponse.json();
    assert.equal(djangoResponse.status, 200);
    assert.equal(djangoBody.listing_type, 'OPPORTUNITY');
    assert.equal(djangoBody.application_url, djangoRecord.application_url);
    assert.equal(fetchState.upstreamRequests.filter(({ url }) => (
      url.hostname === 'www.eacea.ec.europa.eu'
    )).length, 0);
  } finally {
    fetchState.restore();
  }

  const catalogueFetch = mockFetch({
    detailStatus: 404,
    items: [rssItem('Erasmus Programme Detail', 'https://erasmus.example.org/apply/')],
  });
  try {
    const catalogueResponse = await getDetail(
      new Request('http://localhost/api/v1/opportunities/erasmus-programme-detail/'),
      { params: Promise.resolve({ slug: 'erasmus-programme-detail' }) },
    );
    const catalogueBody = await catalogueResponse.json();
    assert.equal(catalogueResponse.status, 200);
    assert.equal(catalogueBody.listing_type, 'CATALOGUE_REFERENCE');
    assert.equal(catalogueBody.application_url, 'https://erasmus.example.org/apply/');
    assert.equal(catalogueBody.verified_sources[0].url, catalogueUrl);
  } finally {
    catalogueFetch.restore();
  }
});
