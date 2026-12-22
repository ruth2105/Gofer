'use client';

import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import {
  AdminApplicationApiRecord,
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

type ApplicationChanges = {
  status?: AdminApplicationApiRecord['status'];
  consultant?: string | null;
  admin_notes?: string;
};

const STATUSES: AdminApplicationApiRecord['status'][] = [
  'DRAFT',
  'SUBMITTED',
  'UNDER_REVIEW',
  'ACCEPTED',
  'REJECTED',
  'WAITLISTED',
  'WITHDRAWN',
];

export function AdminApplicationPanel() {
  const [results, setResults] = useState<PaginatedResponse<AdminApplicationApiRecord> | null>(null);
  const [consultants, setConsultants] = useState<UserApiRecord[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);
  const [changes, setChanges] = useState<Record<string, ApplicationChanges>>({});
  const [savingId, setSavingId] = useState('');
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    Promise.all([
      api.admin.applications({
        page,
        search: search || undefined,
        status: statusFilter
          ? statusFilter as AdminApplicationApiRecord['status']
          : undefined,
      }),
      api.admin.users({ page: 1, role: 'CONSULTANT' }),
    ])
      .then(([applicationResult, userResult]) => {
        if (!active) return;
        setResults(applicationResult);
        setConsultants(userResult.results);
        setChanges({});
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Applications could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, retry, search, statusFilter]);

  const save = async (item: AdminApplicationApiRecord) => {
    const change = changes[item.id] ?? {};
    const payload: ApplicationChanges = {};
    if (change.status !== undefined && change.status !== item.status) {
      payload.status = change.status;
    }
    if (change.consultant !== undefined && change.consultant !== (item.consultant ?? '')) {
      payload.consultant = change.consultant || null;
    }
    if (change.admin_notes !== undefined && change.admin_notes !== item.admin_notes) {
      payload.admin_notes = change.admin_notes;
    }
    if (Object.keys(payload).length === 0) return;

    setSavingId(item.id);
    setError('');
    setNotice('');
    try {
      await api.admin.updateApplication(item.id, payload);
      setNotice(`Application updated for ${item.student_name || item.student_email}.`);
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Application changes could not be saved.'));
    } finally {
      setSavingId('');
    }
  };

  return (
    <AdminPanel>
      <div className="mb-5">
        <h2 className="text-xl font-semibold text-gray-900">Student applications</h2>
        <p className="mt-1 text-sm text-gray-600">
          Review application progress, assign active consultants, and add internal notes.
          Status changes are recorded and notify the student.
        </p>
      </div>
      <div className="mb-4 grid gap-3 sm:grid-cols-2">
        <label className="text-sm font-medium text-gray-700">
          Search applications
          <input
            className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
            value={search}
            onChange={(event) => {
              setLoading(true);
              setPage(1);
              setSearch(event.target.value);
            }}
            placeholder="Student, university, scholarship or program"
          />
        </label>
        <label className="text-sm font-medium text-gray-700">
          Status
          <select
            className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
            value={statusFilter}
            onChange={(event) => {
              setLoading(true);
              setPage(1);
              setStatusFilter(event.target.value);
            }}
          >
            <option value="">All statuses</option>
            {STATUSES.map((value) => (
              <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>
            ))}
          </select>
        </label>
      </div>
      {notice && <AdminNotice>{notice}</AdminNotice>}
      {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
      {loading ? (
        <AdminLoading label="Loading applications…" />
      ) : error && !results ? (
        <AdminError
          message={error}
          onRetry={() => {
            setLoading(true);
            setRetry((value) => value + 1);
          }}
        />
      ) : !results?.results.length ? (
        <AdminEmpty label="No applications match these filters." />
      ) : (
        <>
          <div className="space-y-4">
            {results.results.map((item) => {
              const change = changes[item.id] ?? {};
              const target = item.university_name || item.scholarship_name || 'Target not specified';
              return (
                <article key={item.id} className="rounded-xl border border-gray-200 p-4">
                  <div className="flex flex-wrap justify-between gap-3">
                    <div>
                      <h3 className="font-semibold text-gray-900">{target}</h3>
                      <p className="text-sm text-gray-600">
                        {item.application_type.replaceAll('_', ' ')} · {item.program_name || item.degree_level || 'Program not specified'}
                      </p>
                      <p className="text-sm text-gray-600">
                        Student: {item.student_name || item.student_email} · {item.student_email}
                      </p>
                      <p className="text-xs text-gray-500">
                        Updated {new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(new Date(item.updated_at))}
                        {item.deadline_date ? ` · Deadline ${item.deadline_date}` : ''}
                      </p>
                    </div>
                    <span className="h-fit rounded-full bg-gray-100 px-3 py-1 text-sm font-medium text-gray-800">
                      {item.status.replaceAll('_', ' ')}
                    </span>
                  </div>
                  {item.notes && (
                    <p className="mt-3 whitespace-pre-wrap text-sm text-gray-700">
                      Student notes: {item.notes}
                    </p>
                  )}
                  <div className="mt-4 grid gap-3 sm:grid-cols-2">
                    <label className="text-sm font-medium text-gray-700">
                      Assigned consultant
                      <select
                        className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
                        value={change.consultant ?? item.consultant ?? ''}
                        onChange={(event) => setChanges((current) => ({
                          ...current,
                          [item.id]: { ...current[item.id], consultant: event.target.value },
                        }))}
                      >
                        <option value="">Unassigned</option>
                        {item.consultant && !consultants.some(
                          (consultant) => consultant.id === item.consultant,
                        ) && (
                          <option value={item.consultant} disabled>
                            {item.consultant_name || item.consultant_email || 'Current consultant'}
                          </option>
                        )}
                        {consultants.map((consultant) => (
                          <option
                            key={consultant.id}
                            value={consultant.id}
                            disabled={consultant.is_active === false}
                          >
                            {consultant.full_name || consultant.email} · {consultant.email}
                            {consultant.is_active === false ? ' (inactive)' : ''}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="text-sm font-medium text-gray-700">
                      Application status
                      <select
                        className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
                        value={change.status ?? item.status}
                        onChange={(event) => setChanges((current) => ({
                          ...current,
                          [item.id]: {
                            ...current[item.id],
                            status: event.target.value as AdminApplicationApiRecord['status'],
                          },
                        }))}
                      >
                        {STATUSES.map((value) => (
                          <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>
                        ))}
                      </select>
                    </label>
                    <label className="text-sm font-medium text-gray-700 sm:col-span-2">
                      Internal notes
                      <textarea
                        className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
                        rows={3}
                        value={change.admin_notes ?? item.admin_notes}
                        onChange={(event) => setChanges((current) => ({
                          ...current,
                          [item.id]: { ...current[item.id], admin_notes: event.target.value },
                        }))}
                      />
                    </label>
                  </div>
                  <div className="mt-3 flex justify-end">
                    <Button
                      isLoading={savingId === item.id}
                      disabled={savingId !== '' && savingId !== item.id}
                      onClick={() => void save(item)}
                    >
                      Save changes
                    </Button>
                  </div>
                </article>
              );
            })}
          </div>
          <div className="mt-4 flex items-center justify-between">
            <Button
              variant="outline"
              disabled={!results.previous}
              onClick={() => {
                setLoading(true);
                setPage((value) => Math.max(1, value - 1));
              }}
            >
              Previous
            </Button>
            <span className="text-sm text-gray-600">Page {page} · {results.count} applications</span>
            <Button
              variant="outline"
              disabled={!results.next}
              onClick={() => {
                setLoading(true);
                setPage((value) => value + 1);
              }}
            >
              Next
            </Button>
          </div>
        </>
      )}
    </AdminPanel>
  );
}
