import { NextResponse } from 'next/server';
import { proxyBackendApiRequest } from '../_lib/backend-proxy';

/**
 * Scholarship API endpoint - proxies to Django backend.
 * 
 * This endpoint forwards all scholarship requests to the Django backend API,
 * which returns scholarships from the database including verified source records.
 * 
 * The backend applies appropriate filters:
 * - Published scholarships only
 * - Non-archived status
 * - Future application deadlines
 * - At least one valid, verified source record
 * 
 * Query parameters supported by backend:
 * - search: Text search in name, description, provider
 * - level: Filter by education level (UNDERGRADUATE, POSTGRADUATE, etc.)
 * - country: Filter by target country
 * - type: Filter by scholarship type
 * - program_type: Filter by program type
 * - ordering: Sort results (name, -name, deadline, -deadline)
 * - page: Pagination page number
 */
export async function GET(request: Request) {
  return proxyBackendApiRequest(request, '/scholarships/');
}
