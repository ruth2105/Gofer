'use client';

import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import { PaginatedResponse, SecurityAuditEventApiRecord, api } from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import {
  AdminEmpty,
  AdminError,
  AdminLoading,
  AdminPanel,
} from './AdminManagementPrimitives';

function formatTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' }).format(date);
}

export function AdminActivityPanel() {
  const [results, setResults] = useState<PaginatedResponse<SecurityAuditEventApiRecord> | null>(null);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    api.admin.auditEvents({ page, search: search || undefined })
      .then((response) => {
        if (!active) return;
        setResults(response);
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Administrative activity could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, retry, search]);

  return (
    <AdminPanel>
      <div className="mb-5">
        <h2 className="text-xl font-semibold text-gray-900">Administrative activity log</h2>
        <p className="mt-1 text-sm text-gray-600">Append-only records of administrative changes. Access is restricted to superadmins.</p>
      </div>
      <label className="mb-4 block max-w-md text-sm font-medium text-gray-700">Search action or account email<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={search} onChange={(event) => { setLoading(true); setPage(1); setSearch(event.target.value); }} placeholder="e.g. OPPORTUNITY or admin@example.org" /></label>
      {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
      {loading ? <AdminLoading label="Loading administrative events…" /> : error && !results ? <AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} /> : !results?.results.length ? <AdminEmpty label="No administrative events match this search." /> : (
        <>
          <div className="space-y-3">
            {results.results.map((event) => (
              <article key={event.id} className="rounded-xl border border-gray-200 p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div><h3 className="font-semibold text-gray-900">{event.action.replaceAll('_', ' ')}</h3><p className="mt-1 text-sm text-gray-600">{formatTime(event.created_at)}</p></div>
                  <span className="rounded-full bg-brand-navy/5 px-3 py-1 text-xs font-semibold text-brand-navy">{event.actor_role || 'System'}</span>
                </div>
                <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
                  <div><dt className="font-medium text-gray-500">Actor</dt><dd className="break-all text-gray-900">{event.actor_email || event.actor_id || 'System'}</dd></div>
                  <div><dt className="font-medium text-gray-500">Target</dt><dd className="break-all text-gray-900">{event.target_email || event.target_id || 'Not applicable'}{event.target_role ? ` · ${event.target_role}` : ''}</dd></div>
                  {event.object_type && <div><dt className="font-medium text-gray-500">Managed object</dt><dd className="break-all text-gray-900">{event.object_type}{event.object_id ? ` · ${event.object_id}` : ''}</dd></div>}
                </dl>
                {Object.keys(event.details).length > 0 && <details className="mt-3"><summary className="cursor-pointer text-sm font-medium text-brand-navy">Change details</summary><pre className="mt-2 overflow-x-auto rounded-lg bg-gray-50 p-3 text-xs text-gray-700">{JSON.stringify(event.details, null, 2)}</pre></details>}
              </article>
            ))}
          </div>
          <div className="mt-4 flex items-center justify-between"><Button variant="outline" disabled={!results.previous} onClick={() => { setLoading(true); setPage((value) => Math.max(1, value - 1)); }}>Previous</Button><span className="text-sm text-gray-600">Page {page} · {results.count} events</span><Button variant="outline" disabled={!results.next} onClick={() => { setLoading(true); setPage((value) => value + 1); }}>Next</Button></div>
        </>
      )}
    </AdminPanel>
  );
}
