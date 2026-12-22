import { proxyBackendApiRequest } from '../../../../_lib/backend-proxy';

type RouteContext = {
  params: Promise<{ slug: string }>;
};

export async function POST(request: Request, context: RouteContext) {
  const { slug } = await context.params;
  return proxyBackendApiRequest(
    request,
    `/opportunities/${encodeURIComponent(slug)}/archive/`,
  );
}
