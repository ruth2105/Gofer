import { proxyBackendApiRequest } from '../../_lib/backend-proxy';

export function GET(request: Request) {
  return proxyBackendApiRequest(request, '/opportunities/for-you/');
}
