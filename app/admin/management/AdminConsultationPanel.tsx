'use client';

import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import {
  AdminConsultationApiRecord,
  PaginatedResponse,
  UserApiRecord,
  api,
} from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import {
  AdminEmpty,
  AdminError,
  AdminLoading,
  AdminNotice,
  AdminPanel,
} from './AdminManagementPrimitives';

type ConsultationChanges = {
  status?: AdminConsultationApiRecord['status'];
  consultant?: string;
};

const STATUSES: AdminConsultationApiRecord['status'][] = [
  'PENDING', 'CONFIRMED', 'COMPLETED', 'CANCELLED', 'NO_SHOW',
];

function formatSchedule(item: AdminConsultationApiRecord) {
  const date = new Date(`${item.scheduled_date}T${item.scheduled_time}`);
  const formatted = Number.isNaN(date.getTime())
    ? `${item.scheduled_date} ${item.scheduled_time}`
    : new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' }).format(date);
  return `${formatted} (${item.timezone})`;
}

export function AdminConsultationPanel() {
  const [results, setResults] = useState<PaginatedResponse<AdminConsultationApiRecord> | null>(null);
  const [consultants, setConsultants] = useState<UserApiRecord[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);
  const [changes, setChanges] = useState<Record<string, ConsultationChanges>>({});
  const [savingId, setSavingId] = useState('');
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    Promise.all([
      api.admin.consultations({
        page,
        search: search || undefined,
        status: statusFilter
          ? statusFilter as AdminConsultationApiRecord['status']
          : undefined,
      }),
      api.admin.users({ page: 1, role: 'CONSULTANT' }),
    ])
      .then(([consultationResult, userResult]) => {
        if (!active) return;
        setResults(consultationResult);
        setConsultants(userResult.results);
        setChanges({});
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Consultations could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, retry, search, statusFilter]);

  const save = async (item: AdminConsultationApiRecord) => {
    const change = changes[item.id] ?? {};
    setSavingId(item.id);
    setError('');
    setNotice('');
    try {
      await api.admin.updateConsultation(item.id, {
        status: change.status ?? item.status,
        consultant: change.consultant ?? item.consultant,
      });
      setNotice(`Consultation updated for ${item.student_name || item.student_email}.`);
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Consultation changes could not be saved.'));
    } finally {
      setSavingId('');
    }
  };

  return (
    <AdminPanel>
      <div className="mb-5">
        <h2 className="text-xl font-semibold text-gray-900">Consultation requests</h2>
        <p className="mt-1 text-sm text-gray-600">Assign an active consultant and update request status. Meeting credentials and private notes are not exposed in this management view.</p>
      </div>
      <div className="mb-4 grid gap-3 sm:grid-cols-2">
        <label className="text-sm font-medium text-gray-700">Search requests<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={search} onChange={(event) => { setLoading(true); setPage(1); setSearch(event.target.value); }} placeholder="Student, consultant or title" /></label>
        <label className="text-sm font-medium text-gray-700">Status<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={statusFilter} onChange={(event) => { setLoading(true); setPage(1); setStatusFilter(event.target.value); }}><option value="">All statuses</option>{STATUSES.map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
      </div>
      {notice && <AdminNotice>{notice}</AdminNotice>}
      {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
      {loading ? <AdminLoading label="Loading consultation history…" /> : error && !results ? <AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} /> : !results?.results.length ? <AdminEmpty label="No consultation requests match these filters." /> : (
        <>
          <div className="space-y-4">
            {results.results.map((item) => {
              const change = changes[item.id] ?? {};
              return (
                <article key={item.id} className="rounded-xl border border-gray-200 p-4">
                  <div className="flex flex-wrap justify-between gap-3">
                    <div>
                      <h3 className="font-semibold text-gray-900">{item.title}</h3>
                      <p className="text-sm text-gray-600">Student: {item.student_name || item.student_email} · {item.student_email}</p>
                      <p className="text-sm text-gray-600">Scheduled: {formatSchedule(item)}</p>
                      <p className="text-sm text-gray-600">Service: {item.service_title || 'No linked service'} · {item.duration_minutes} minutes</p>
                      <p className="text-xs text-gray-500">Requested {new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(new Date(item.created_at))}{item.completed_at ? ` · Completed ${new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(new Date(item.completed_at))}` : ''}</p>
                    </div>
                    <span className="h-fit rounded-full bg-gray-100 px-3 py-1 text-sm font-medium text-gray-800">{item.status.replaceAll('_', ' ')}</span>
                  </div>
                  {item.description && <p className="mt-3 whitespace-pre-wrap text-sm text-gray-700">{item.description}</p>}
                  <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
                    <label className="text-sm font-medium text-gray-700">Assigned consultant<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={change.consultant ?? item.consultant} onChange={(event) => setChanges((current) => ({ ...current, [item.id]: { ...current[item.id], consultant: event.target.value } }))}>{consultants.map((consultant) => <option key={consultant.id} value={consultant.id} disabled={consultant.is_active === false && consultant.id !== item.consultant}>{consultant.full_name || consultant.email} · {consultant.email}{consultant.is_active === false ? ' (inactive)' : ''}</option>)}</select></label>
                    <label className="text-sm font-medium text-gray-700">Request status<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={change.status ?? item.status} onChange={(event) => setChanges((current) => ({ ...current, [item.id]: { ...current[item.id], status: event.target.value as AdminConsultationApiRecord['status'] } }))}>{STATUSES.map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
                    <Button isLoading={savingId === item.id} disabled={savingId !== '' && savingId !== item.id} onClick={() => void save(item)}>Save changes</Button>
                  </div>
                </article>
              );
            })}
          </div>
          <div className="mt-4 flex items-center justify-between"><Button variant="outline" disabled={!results.previous} onClick={() => { setLoading(true); setPage((value) => Math.max(1, value - 1)); }}>Previous</Button><span className="text-sm text-gray-600">Page {page} · {results.count} requests</span><Button variant="outline" disabled={!results.next} onClick={() => { setLoading(true); setPage((value) => value + 1); }}>Next</Button></div>
        </>
      )}
    </AdminPanel>
  );
}
