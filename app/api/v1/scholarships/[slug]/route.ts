import { proxyBackendApiRequest } from '../../_lib/backend-proxy';

/**
 * Scholarship detail endpoint - proxies to Django backend.
 * 
 * This endpoint forwards scholarship detail requests to the Django backend API,
 * which returns complete scholarship information from the database including
 * all verified source records and metadata.
 * 
 * Supports all scholarship providers stored in the database, not just Erasmus.
 */
export async function GET(
  request: Request,
  context: { params: Promise<{ slug: string }> },
) {
  const { slug } = await context.params;
  return proxyBackendApiRequest(request, `/scholarships/${slug}/`);
}
