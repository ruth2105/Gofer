import { proxyBackendApiRequest } from '../../_lib/backend-proxy';

export function GET(request: Request) {
  return proxyBackendApiRequest(request, '/scholarships/admin/');
}

export function POST(request: Request) {
  return proxyBackendApiRequest(request, '/scholarships/admin/');
}
