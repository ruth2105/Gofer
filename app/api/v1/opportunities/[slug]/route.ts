import { proxyBackendApiRequest } from '../../_lib/backend-proxy.ts';
import { erasmusCatalogueUrl, getErasmusMundusCatalogue } from '../../_lib/eacea-catalogue.ts';
import { toCatalogueOpportunity } from '../../_lib/opportunity-feed.ts';

export async function GET(
  request: Request,
  context: { params: Promise<{ slug: string }> },
) {
  const { slug } = await context.params;
  const upstreamRequest = new Request(request.url, {
    headers: { accept: 'application/json' },
  });
  const djangoResponse = await proxyBackendApiRequest(
    upstreamRequest,
    `/opportunities/${encodeURIComponent(slug)}/`,
  );
  if (djangoResponse.status !== 404) {
    if (djangoResponse.ok) {
      const record = await djangoResponse.json() as Record<string, unknown>;
      return Response.json(
        { ...record, listing_type: 'OPPORTUNITY' },
        { headers: { 'Cache-Control': 'no-store' } },
      );
    }
    return djangoResponse;
  }

  let programs;
  try {
    programs = await getErasmusMundusCatalogue();
  } catch (error) {
    console.error('Unable to load the official EACEA opportunity detail.', error);
    return Response.json(
      { detail: 'The official catalogue is temporarily unavailable. Please try again later.' },
      { status: 502 },
    );
  }

  const program = programs.find((item) => item.slug === slug);
  if (!program) {
    return Response.json({ detail: 'Opportunity not found.' }, { status: 404 });
  }
  return Response.json(
    toCatalogueOpportunity(program, erasmusCatalogueUrl),
    { headers: { 'Cache-Control': 'public, s-maxage=3600, stale-while-revalidate=86400' } },
  );
}
