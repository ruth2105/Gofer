'use client';

import { FormEvent, useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import {
  PaginatedResponse,
  ScholarshipApiRecord,
  api,
} from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import {
  AdminEmpty,
  AdminError,
  AdminLoading,
  AdminPanel,
} from './AdminManagementPrimitives';

type ScholarshipDraft = {
  name: string;
  provider: string;
  country: string;
  type: string;
  level: string;
  status: ScholarshipApiRecord['status'];
  application_deadline: string;
  application_url: string;
  website_url: string;
  source_url: string;
};

const EMPTY_DRAFT: ScholarshipDraft = {
  name: '',
  provider: '',
  country: '',
  type: 'UNKNOWN',
  level: 'UNKNOWN',
  status: 'OPEN',
  application_deadline: '',
  application_url: '',
  website_url: '',
  source_url: '',
};

export function AdminScholarshipPanel() {
  const [results, setResults] = useState<PaginatedResponse<ScholarshipApiRecord> | null>(null);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState<ScholarshipApiRecord | null>(null);
  const [draft, setDraft] = useState<ScholarshipDraft>(EMPTY_DRAFT);
  const [error, setError] = useState('');
  const [formError, setFormError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    api.admin.scholarships({ page, search: search || undefined })
      .then((response) => {
        if (!active) return;
        setResults(response);
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Scholarships could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, retry, search]);

  const setField = <K extends keyof ScholarshipDraft>(
    key: K,
    value: ScholarshipDraft[K]
  ) => {
    setDraft((current) => ({ ...current, [key]: value }));
  };

  const edit = (scholarship: ScholarshipApiRecord) => {
    setEditing(scholarship);
    setDraft({
      name: scholarship.name,
      provider: scholarship.provider,
      country: scholarship.country,
      type: scholarship.type,
      level: scholarship.level,
      status: scholarship.status,
      application_deadline: scholarship.application_deadline ?? '',
      application_url: scholarship.application_url ?? '',
      website_url: scholarship.website_url ?? '',
      source_url: scholarship.source_records?.find(
        (record) => record.record_kind === 'SCHOLARSHIP',
      )?.official_source_url ?? '',
    });
    setFormError('');
  };

  const evidenceFactsChanged = editing ? (
    editing.name !== draft.name
    || editing.provider !== draft.provider
    || editing.country !== draft.country
    || editing.type !== draft.type
    || editing.level !== draft.level
    || (editing.application_deadline ?? '') !== draft.application_deadline
    || (editing.application_url ?? '') !== draft.application_url
    || (editing.website_url ?? '') !== draft.website_url
  ) : false;
  const currentSourceUrl = editing?.source_records?.find(
    (record) => record.record_kind === 'SCHOLARSHIP',
  )?.official_source_url ?? '';
  const evidenceNeedsReplacement = Boolean(
    editing
    && (
      evidenceFactsChanged
      || !currentSourceUrl
      || draft.source_url.trim() !== currentSourceUrl
    ),
  );

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setFormError('');
    setNotice('');
    if (evidenceNeedsReplacement && !draft.source_url.trim()) {
      setFormError('Provide the current official source URL before saving changed scholarship facts.');
      setSaving(false);
      return;
    }

    const payload: Partial<ScholarshipApiRecord> = {
      name: draft.name,
      provider: draft.provider,
      country: draft.country,
      type: draft.type,
      level: draft.level,
      status: draft.status,
      application_deadline: draft.application_deadline || null,
      application_url: draft.application_url,
      website_url: draft.website_url,
    };
    try {
      if (editing) {
        await api.admin.updateScholarship(editing.slug, payload);
        if (evidenceNeedsReplacement) {
          await api.admin.replaceScholarshipEvidence(
            editing.slug,
            draft.source_url.trim(),
          );
          setNotice(
            'Scholarship updated. Source evidence was saved and must be re-verified before publication.',
          );
        } else {
          setNotice('Scholarship updated.');
        }
      } else {
        await api.admin.createScholarship({
          ...payload,
          source_url: draft.source_url,
        });
        setNotice('Scholarship created as an unpublished draft. Verify its source before publishing.');
      }
      setEditing(null);
      setDraft(EMPTY_DRAFT);
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setFormError(getApiErrorMessage(
        requestError,
        editing && evidenceNeedsReplacement
          ? 'Scholarship facts may have been saved, but source evidence could not be replaced. Keep it unpublished and retry the evidence update.'
          : 'Scholarship changes could not be saved.',
      ));
    } finally {
      setSaving(false);
    }
  };

  const runAction = async (
    scholarship: ScholarshipApiRecord,
    action: 'publish' | 'reject' | 'archive'
  ) => {
    const actionLabel = action === 'publish'
      ? 'published'
      : action === 'reject'
        ? 'rejected'
        : 'archived';
    setLoading(true);
    setError('');
    setNotice('');
    try {
      if (action === 'publish') {
        await api.admin.publishScholarship(scholarship.slug);
      } else if (action === 'reject') {
        await api.admin.rejectScholarship(scholarship.slug);
      } else {
        await api.admin.archiveScholarship(scholarship.slug);
      }
      setNotice(`Scholarship ${actionLabel}.`);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setLoading(false);
      setError(getApiErrorMessage(requestError, `Scholarship could not be ${actionLabel}.`));
    }
  };

  return (
    <div className="space-y-5">
      <AdminPanel>
        <h3 className="text-lg font-semibold text-gray-900">Scholarship listings</h3>
        <p className="mb-4 mt-1 text-sm text-gray-600">
          New entries remain unpublished until their official source is verified in Sources &amp; collection.
        </p>
        <label className="mb-4 block text-sm font-medium text-gray-700">
          Search
          <input
            className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
            value={search}
            onChange={(event) => {
              setLoading(true);
              setPage(1);
              setSearch(event.target.value);
            }}
            placeholder="Scholarship or provider"
          />
        </label>
        {notice && <p className="mb-3 text-sm text-emerald-700" role="status">{notice}</p>}
        {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
        {loading ? <AdminLoading label="Loading scholarships…" /> : error && !results ? (
          <AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} />
        ) : !results?.results.length ? <AdminEmpty label="No scholarships found." /> : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[780px] text-left text-sm">
                <thead className="border-b border-gray-200 text-xs uppercase text-gray-500">
                  <tr><th className="py-3 pr-4">Scholarship</th><th className="py-3 pr-4">Status</th><th className="py-3 pr-4">Source evidence</th><th className="py-3">Actions</th></tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {results.results.map((scholarship) => (
                    <tr key={scholarship.id} className="align-top">
                      <td className="py-4 pr-4">
                        <p className="font-semibold text-gray-900">{scholarship.name}</p>
                        <p className="text-gray-600">{scholarship.provider} · {scholarship.country}</p>
                      </td>
                      <td className="py-4 pr-4">{scholarship.status}<br /><span className="text-gray-500">{scholarship.is_published ? 'Published' : 'Unpublished'}</span></td>
                      <td className="py-4 pr-4">
                        {scholarship.source_records?.[0] ? (
                          <>
                            <a className="text-brand-navy underline" href={scholarship.source_records[0].official_source_url} target="_blank" rel="noreferrer">Official source</a>
                            <p className="text-gray-500">{scholarship.source_records[0].verification_status}</p>
                          </>
                        ) : <span className="text-gray-500">No source record</span>}
                      </td>
                      <td className="py-4">
                        <div className="flex flex-wrap gap-2">
                          <Button size="sm" variant="outline" onClick={() => edit(scholarship)}>Edit</Button>
                          {!scholarship.is_published && scholarship.status !== 'ARCHIVED' && (
                            <Button
                              size="sm"
                              onClick={() => void runAction(scholarship, 'publish')}
                              disabled={!scholarship.source_records?.length || scholarship.source_records.some(
                                (record) => record.verification_status !== 'VERIFIED'
                                  || record.source_status !== 'AVAILABLE',
                              )}
                              title="All linked official source records must be verified before publishing."
                            >
                              Publish
                            </Button>
                          )}
                          {scholarship.status !== 'CLOSED' && scholarship.status !== 'ARCHIVED' && (
                            <Button size="sm" variant="outline" onClick={() => void runAction(scholarship, 'reject')}>Reject</Button>
                          )}
                          {scholarship.status !== 'ARCHIVED' && (
                            <Button size="sm" variant="outline" onClick={() => void runAction(scholarship, 'archive')}>Archive</Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between">
              <Button variant="outline" disabled={!results.previous} onClick={() => { setLoading(true); setPage((value) => Math.max(1, value - 1)); }}>Previous</Button>
              <span className="text-sm text-gray-600">Page {page} · {results.count} total</span>
              <Button variant="outline" disabled={!results.next} onClick={() => { setLoading(true); setPage((value) => value + 1); }}>Next</Button>
            </div>
          </>
        )}
      </AdminPanel>

      <AdminPanel>
        <h3 className="text-lg font-semibold text-gray-900">{editing ? 'Edit scholarship' : 'Create scholarship draft'}</h3>
        {formError && <p className="mb-3 text-sm text-red-700" role="alert">{formError}</p>}
        <form className="grid gap-4 md:grid-cols-2" onSubmit={(event) => void save(event)}>
          <label className="text-sm font-medium text-gray-700">Name<input required maxLength={300} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.name} onChange={(event) => setField('name', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Provider<input required maxLength={200} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.provider} onChange={(event) => setField('provider', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Country<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.country} onChange={(event) => setField('country', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Type<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.type} onChange={(event) => setField('type', event.target.value)}>{['UNKNOWN', 'FULL', 'PARTIAL', 'MERIT', 'NEED', 'RESEARCH', 'ATHLETIC'].map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Study level<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.level} onChange={(event) => setField('level', event.target.value)}>{['UNKNOWN', 'UNDERGRADUATE', 'GRADUATE', 'POSTGRADUATE', 'DOCTORATE', 'POSTDOCTORAL', 'RESEARCH', 'EXCHANGE', 'SHORT_COURSE', 'SUMMER_SCHOOL', 'WINTER_SCHOOL', 'FELLOWSHIP', 'ALL'].map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Status<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.status} onChange={(event) => setField('status', event.target.value as ScholarshipDraft['status'])}>{(['UNKNOWN', 'OPEN', 'UPCOMING', 'CLOSED', 'EXPIRED', 'ARCHIVED'] as const).map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Application deadline<input type="date" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.application_deadline} onChange={(event) => setField('application_deadline', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Application URL<input type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.application_url} onChange={(event) => setField('application_url', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Provider website<input type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.website_url} onChange={(event) => setField('website_url', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700 md:col-span-2">
            Official source evidence URL
            <input
              required={!editing || evidenceNeedsReplacement}
              type="url"
              className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
              value={draft.source_url}
              onChange={(event) => setField('source_url', event.target.value)}
            />
            {editing && evidenceFactsChanged && (
              <span className="mt-1 block text-xs text-amber-700">
                Changing verified facts will unpublish the scholarship until this official evidence is reviewed again.
              </span>
            )}
          </label>
          <div className="flex flex-wrap gap-3 md:col-span-2">
            <Button type="submit" isLoading={saving}>{editing ? 'Save scholarship' : 'Create draft'}</Button>
            {editing && <Button type="button" variant="outline" onClick={() => { setEditing(null); setDraft(EMPTY_DRAFT); }}>Cancel edit</Button>}
          </div>
        </form>
      </AdminPanel>
    </div>
  );
}
