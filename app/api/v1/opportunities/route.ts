import { proxyBackendApiRequest } from '../_lib/backend-proxy.ts';
import { erasmusCatalogueUrl, getErasmusMundusCatalogue } from '../_lib/eacea-catalogue.ts';
import { buildOpportunityFeed } from '../_lib/opportunity-feed.ts';

import type { ErasmusMundusProgram } from '../_lib/eacea-catalogue';
import type { OpportunityApiRecord } from '@/lib/api/client';

type DjangoOpportunityPage = {
  count: number;
  next: string | null;
  results: OpportunityApiRecord[];
};

const MAX_BACKEND_PAGES = 100;

async function getPublishedDjangoOpportunities(requestUrl: URL) {
  const records: DjangoOpportunityPage['results'] = [];
  let page = 1;

  while (page <= MAX_BACKEND_PAGES) {
    const upstreamUrl = new URL(requestUrl);
    upstreamUrl.searchParams.set('page', String(page));
    const upstreamRequest = new Request(upstreamUrl, {
      headers: { accept: 'application/json' },
    });
    const response = await proxyBackendApiRequest(
      upstreamRequest,
      '/opportunities/',
    );
    if (!response.ok) {
      throw new Error(`Django opportunities returned HTTP ${response.status}.`);
    }

    const body = await response.json() as DjangoOpportunityPage;
    if (!Array.isArray(body.results) || typeof body.count !== 'number') {
      throw new Error('Django opportunities returned an invalid paginated response.');
    }
    records.push(...body.results);
    if (!body.next) return records;
    page += 1;
  }

  throw new Error(`Django opportunities exceed the ${MAX_BACKEND_PAGES}-page feed limit.`);
}

export async function GET(request: Request) {
  const requestUrl = new URL(request.url);

  let djangoRecords: DjangoOpportunityPage['results'];
  try {
    djangoRecords = await getPublishedDjangoOpportunities(requestUrl);
  } catch (error) {
    console.error('Unable to load published Django opportunities.', error);
    return Response.json(
      { detail: 'Published opportunities are temporarily unavailable. Please try again later.' },
      { status: 502 },
    );
  }

  let cataloguePrograms: ErasmusMundusProgram[] = [];
  let eaceaAvailable = true;
  try {
    cataloguePrograms = await getErasmusMundusCatalogue();
  } catch (error) {
    eaceaAvailable = false;
    console.error('Unable to load the official EACEA opportunity catalogue.', error);
  }

  return Response.json(
    buildOpportunityFeed(
      requestUrl.toString(),
      djangoRecords,
      cataloguePrograms,
      erasmusCatalogueUrl,
      eaceaAvailable,
    ),
  );
}
