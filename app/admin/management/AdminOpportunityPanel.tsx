'use client';

import { FormEvent, useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import {
  AdminOpportunitySourceApiRecord,
  AdminOpportunitySourceRecordApiRecord,
  OpportunityApiRecord,
  PaginatedResponse,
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

type OpportunityDraft = {
  title: string;
  short_description: string;
  description: string;
  organization: string;
  country: string;
  location: string;
  category: OpportunityApiRecord['category'];
  level: OpportunityApiRecord['level'];
  eligibility_scope: NonNullable<OpportunityApiRecord['eligibility_scope']>;
  eligible_nationalities: string;
  excluded_nationalities: string;
  eligibility: string;
  eligibility_notes: string;
  benefits: string;
  documents_required: string;
  required_skills: string;
  employment_type: OpportunityApiRecord['employment_type'];
  work_mode: OpportunityApiRecord['work_mode'];
  compensation_status: OpportunityApiRecord['compensation_status'];
  compensation_amount: string;
  compensation_currency: string;
  compensation_period: OpportunityApiRecord['compensation_period'];
  duration: string;
  experience_requirement: string;
  minimum_experience_years: string;
  application_deadline: string;
  application_url: string;
  official_website: string;
  status: OpportunityApiRecord['status'];
  is_featured: boolean;
};

const EMPTY_DRAFT: OpportunityDraft = {
  title: '',
  short_description: '',
  description: '',
  organization: '',
  country: '',
  location: '',
  category: 'OTHER',
  level: 'ALL_LEVELS',
  eligibility_scope: 'UNSPECIFIED',
  eligible_nationalities: '',
  excluded_nationalities: '',
  eligibility: '',
  eligibility_notes: '',
  benefits: '',
  documents_required: '',
  required_skills: '',
  employment_type: 'UNKNOWN',
  work_mode: 'UNKNOWN',
  compensation_status: 'UNKNOWN',
  compensation_amount: '',
  compensation_currency: '',
  compensation_period: '',
  duration: '',
  experience_requirement: '',
  minimum_experience_years: '',
  application_deadline: '',
  application_url: '',
  official_website: '',
  status: 'OPEN',
  is_featured: false,
};

const CATEGORIES: OpportunityApiRecord['category'][] = [
  'JOB', 'INTERNSHIP', 'FELLOWSHIP', 'EXCHANGE', 'TRAINING',
  'RESEARCH', 'CONFERENCE', 'VOLUNTEERING', 'COMPETITION', 'GRANT', 'OTHER',
];
const LEVELS: OpportunityApiRecord['level'][] = [
  'UNKNOWN', 'HIGH_SCHOOL', 'UNDERGRADUATE', 'GRADUATE', 'POSTGRADUATE', 'DOCTORATE', 'ALL_LEVELS',
];
const VERIFICATION_STATUSES: AdminOpportunitySourceRecordApiRecord['verification_status'][] = [
  'DISCOVERED', 'NEEDS_REVIEW', 'VERIFIED', 'REJECTED', 'EXPIRED', 'SOURCE_UNAVAILABLE',
];

function splitList(value: string) {
  return value.split(/[\n,]/).map((part) => part.trim()).filter(Boolean);
}

function asDraft(item?: OpportunityApiRecord): OpportunityDraft {
  if (!item) return EMPTY_DRAFT;
  return {
    title: item.title,
    short_description: item.short_description,
    description: item.description,
    organization: item.organization,
    country: item.country,
    location: item.location,
    category: item.category,
    level: item.level,
    eligibility_scope: item.eligibility_scope ?? 'UNSPECIFIED',
    eligible_nationalities: (item.eligible_nationalities ?? []).join(', '),
    excluded_nationalities: (item.excluded_nationalities ?? []).join(', '),
    eligibility: item.eligibility.join('\n'),
    eligibility_notes: item.eligibility_notes ?? '',
    benefits: item.benefits.join('\n'),
    documents_required: (item.documents_required ?? []).join('\n'),
    required_skills: item.required_skills.join('\n'),
    employment_type: item.employment_type,
    work_mode: item.work_mode,
    compensation_status: item.compensation_status,
    compensation_amount: item.compensation_amount ?? '',
    compensation_currency: item.compensation_currency,
    compensation_period: item.compensation_period,
    duration: item.duration,
    experience_requirement: item.experience_requirement,
    minimum_experience_years: item.minimum_experience_years === null
      ? ''
      : String(item.minimum_experience_years),
    application_deadline: item.application_deadline ?? '',
    application_url: item.application_url,
    official_website: item.official_website,
    status: item.status,
    is_featured: item.is_featured,
  };
}

function formatDate(value: string | null) {
  if (!value) return 'No deadline';
  const date = new Date(`${value}T00:00:00`);
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(date);
}

export function AdminOpportunityPanel() {
  const [results, setResults] = useState<PaginatedResponse<OpportunityApiRecord> | null>(null);
  const [sources, setSources] = useState<AdminOpportunitySourceApiRecord[]>([]);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [sourceFilter, setSourceFilter] = useState('');
  const [verification, setVerification] = useState('');
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState<OpportunityApiRecord | null>(null);
  const [draft, setDraft] = useState<OpportunityDraft>(EMPTY_DRAFT);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.admin.opportunities({
        page,
        search: search || undefined,
        category: category ? category as OpportunityApiRecord['category'] : undefined,
        source: sourceFilter || undefined,
        verification_status: verification
          ? verification as AdminOpportunitySourceRecordApiRecord['verification_status']
          : undefined,
      }),
      api.admin.sources({ page: 1 }),
    ])
      .then(([opportunities, sourceResult]) => {
        if (!active) return;
        setResults(opportunities);
        setSources(sourceResult.results);
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Opportunities could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [category, page, retry, search, sourceFilter, verification]);

  const updateDraft = <K extends keyof OpportunityDraft>(key: K, value: OpportunityDraft[K]) => {
    setDraft((current) => ({ ...current, [key]: value }));
  };

  const saveOpportunity = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setLoading(true);
    setFormError('');
    setNotice('');
    const payload: Partial<OpportunityApiRecord> = {
      ...draft,
      eligibility: splitList(draft.eligibility),
      eligible_nationalities: splitList(draft.eligible_nationalities).map((code) => code.toUpperCase()),
      excluded_nationalities: splitList(draft.excluded_nationalities).map((code) => code.toUpperCase()),
      benefits: splitList(draft.benefits),
      documents_required: splitList(draft.documents_required),
      required_skills: splitList(draft.required_skills),
      compensation_amount: draft.compensation_amount || null,
      application_deadline: draft.application_deadline || null,
      minimum_experience_years: draft.minimum_experience_years
        ? Number(draft.minimum_experience_years)
        : null,
    };
    try {
      if (editing) {
        await api.admin.updateOpportunity(editing.slug, payload);
        setNotice('Opportunity updated.');
      } else {
        await api.admin.createOpportunity(payload);
        setNotice('Opportunity created as an unpublished record.');
      }
      setEditing(null);
      setDraft(EMPTY_DRAFT);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setFormError(getApiErrorMessage(requestError, 'The opportunity could not be saved.'));
    } finally {
      setSaving(false);
    }
  };

  const edit = (item: OpportunityApiRecord) => {
    setEditing(item);
    setDraft(asDraft(item));
    setFormError('');
    setNotice('');
  };

  const updateStatus = async (
    item: OpportunityApiRecord,
    values: Partial<OpportunityApiRecord>,
    successMessage: string
  ) => {
    setLoading(true);
    setNotice('');
    setError('');
    try {
      await api.admin.updateOpportunity(item.slug, values);
      setNotice(successMessage);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Opportunity status could not be updated.'));
    }
  };

  const archiveOpportunity = async (item: OpportunityApiRecord) => {
    setLoading(true);
    setNotice('');
    setError('');
    try {
      await api.admin.archiveOpportunity(item.slug);
      setNotice('Opportunity archived.');
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Opportunity could not be archived.'));
    } finally {
      setLoading(false);
    }
  };

  const moderate = async (
    record: AdminOpportunitySourceRecordApiRecord,
    action: 'verify' | 'reject' | 'needs-review'
  ) => {
    setLoading(true);
    setError('');
    setNotice('');
    try {
      await api.admin.moderateSourceRecord(record.id, action);
      const actionLabel = action === 'verify' ? 'verified' : action === 'reject' ? 'rejected' : 'returned for review';
      setNotice(`Source record ${actionLabel}.`);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Source record moderation failed.'));
    }
  };

  const startCreate = () => {
    setEditing(null);
    setDraft(EMPTY_DRAFT);
    setFormError('');
  };

  const recordActions = (records: AdminOpportunitySourceRecordApiRecord[] | undefined) => (
    records?.length ? (
      <details className="mt-2">
        <summary className="cursor-pointer text-sm font-medium text-brand-navy">
          Source verification ({records.length})
        </summary>
        <div className="mt-2 space-y-3">
          {records.map((record) => (
            <div key={record.id} className="rounded-lg border border-gray-200 p-3 text-sm">
              <p className="font-medium text-gray-900">{record.source_name} · {record.verification_status}</p>
              <p className="mt-1 text-gray-600">
                Deadline: {formatDate(record.normalized_deadline)} · Seen {formatDate(record.last_seen_at.slice(0, 10))}
              </p>
              <a className="mt-1 inline-block text-brand-navy underline" href={record.official_source_url} target="_blank" rel="noreferrer">
                Official source
              </a>
              <div className="mt-2 flex flex-wrap gap-2">
                <Button size="sm" variant="outline" onClick={() => void moderate(record, 'verify')} disabled={record.verification_status === 'VERIFIED'}>
                  Approve / verify
                </Button>
                <Button size="sm" variant="outline" onClick={() => void moderate(record, 'needs-review')}>
                  Needs review
                </Button>
                <Button size="sm" variant="outline" onClick={() => void moderate(record, 'reject')} disabled={record.verification_status === 'REJECTED'}>
                  Reject
                </Button>
              </div>
            </div>
          ))}
        </div>
      </details>
    ) : <p className="mt-2 text-sm text-gray-500">No collected source records linked.</p>
  );

  return (
    <div className="space-y-5">
      <AdminPanel>
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">Opportunity management</h2>
            <p className="mt-1 text-sm text-gray-600">Review official evidence before publishing. Publishing requires at least one verified active source record.</p>
          </div>
          <Button onClick={startCreate}>Create opportunity</Button>
        </div>

        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-sm font-medium text-gray-700">
            Search
            <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={search} onChange={(event) => { setLoading(true); setPage(1); setSearch(event.target.value); }} placeholder="Title or organization" />
          </label>
          <label className="text-sm font-medium text-gray-700">
            Category
            <select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={category} onChange={(event) => { setLoading(true); setPage(1); setCategory(event.target.value); }}>
              <option value="">All categories</option>
              {CATEGORIES.map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}
            </select>
          </label>
          <label className="text-sm font-medium text-gray-700">
            Source
            <select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={sourceFilter} onChange={(event) => { setLoading(true); setPage(1); setSourceFilter(event.target.value); }}>
              <option value="">All sources</option>
              {sources.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </label>
          <label className="text-sm font-medium text-gray-700">
            Verification
            <select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={verification} onChange={(event) => { setLoading(true); setPage(1); setVerification(event.target.value); }}>
              <option value="">All verification states</option>
              {VERIFICATION_STATUSES.map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}
            </select>
          </label>
        </div>
        {notice && <AdminNotice>{notice}</AdminNotice>}
        {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
        {loading ? <AdminLoading label="Loading opportunities…" /> : error && !results ? (
          <AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} />
        ) : !results?.results.length ? <AdminEmpty label="No opportunities match these filters." /> : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[850px] text-left text-sm">
                <thead className="border-b border-gray-200 text-xs uppercase text-gray-500">
                  <tr><th className="py-3 pr-4">Opportunity</th><th className="py-3 pr-4">Category / status</th><th className="py-3 pr-4">Deadline</th><th className="py-3 pr-4">Official links</th><th className="py-3">Actions</th></tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {results.results.map((item) => (
                    <tr key={item.id} className="align-top">
                      <td className="py-4 pr-4">
                        <p className="font-semibold text-gray-900">{item.title}</p>
                        <p className="text-gray-600">{item.organization}{item.country ? ` · ${item.country}` : ''}</p>
                        <p className="mt-1 text-xs text-gray-500">{item.is_published ? 'Published' : 'Unpublished'} · {item.status}</p>
                      </td>
                      <td className="py-4 pr-4">{item.category.replaceAll('_', ' ')}<br /><span className="text-gray-500">{item.level.replaceAll('_', ' ')}</span></td>
                      <td className="py-4 pr-4 whitespace-nowrap">{formatDate(item.application_deadline)}</td>
                      <td className="py-4 pr-4">
                        {item.application_url && <a className="block text-brand-navy underline" href={item.application_url} target="_blank" rel="noreferrer">Application</a>}
                        {item.official_website && <a className="block text-brand-navy underline" href={item.official_website} target="_blank" rel="noreferrer">Organization</a>}
                        {recordActions(item.source_records)}
                      </td>
                      <td className="py-4">
                        <div className="flex flex-wrap gap-2">
                          <Button size="sm" variant="outline" onClick={() => edit(item)}>Edit</Button>
                          {!item.is_published && item.status !== 'ARCHIVED' && (
                            <Button size="sm" onClick={() => void updateStatus(item, { is_published: true }, 'Opportunity published.')}>Publish</Button>
                          )}
                          {item.is_published && (
                            <Button size="sm" variant="outline" onClick={() => void updateStatus(item, { is_published: false }, 'Opportunity unpublished.')}>Unpublish</Button>
                          )}
                          {item.status !== 'CLOSED' && (
                            <Button size="sm" variant="outline" onClick={() => void updateStatus(item, { is_published: false, status: 'CLOSED' }, 'Opportunity closed and unpublished.')}>Close</Button>
                          )}
                          {item.status !== 'ARCHIVED' && (
                            <Button size="sm" variant="outline" onClick={() => void archiveOpportunity(item)}>Archive</Button>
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
        <h3 className="text-lg font-semibold text-gray-900">{editing ? 'Edit opportunity' : 'Create opportunity'}</h3>
        <p className="mb-4 mt-1 text-sm text-gray-600">Changes are saved to the existing opportunity API. A listing must be verified before publication.</p>
        {formError && <p className="mb-3 text-sm text-red-700" role="alert">{formError}</p>}
        <form className="grid gap-4 md:grid-cols-2" onSubmit={(event) => void saveOpportunity(event)}>
          <label className="text-sm font-medium text-gray-700">Title<input required maxLength={300} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.title} onChange={(event) => updateDraft('title', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Organization<input required maxLength={300} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.organization} onChange={(event) => updateDraft('organization', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Category<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.category} onChange={(event) => updateDraft('category', event.target.value as OpportunityDraft['category'])}>{CATEGORIES.map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Education level<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.level} onChange={(event) => updateDraft('level', event.target.value as OpportunityDraft['level'])}>{LEVELS.map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Country<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.country} onChange={(event) => updateDraft('country', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Location<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.location} onChange={(event) => updateDraft('location', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700 md:col-span-2">Short description<input maxLength={500} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.short_description} onChange={(event) => updateDraft('short_description', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700 md:col-span-2">Description<textarea required rows={4} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.description} onChange={(event) => updateDraft('description', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Application deadline<input type="date" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.application_deadline} onChange={(event) => updateDraft('application_deadline', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Status<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.status} onChange={(event) => updateDraft('status', event.target.value as OpportunityDraft['status'])}>{(['UPCOMING', 'OPEN', 'CLOSED', 'EXPIRED', 'ARCHIVED'] as const).map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Application URL<input type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.application_url} onChange={(event) => updateDraft('application_url', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Official website<input type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.official_website} onChange={(event) => updateDraft('official_website', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Eligibility details (one per line)<textarea rows={2} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.eligibility} onChange={(event) => updateDraft('eligibility', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Benefits (one per line)<textarea rows={2} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.benefits} onChange={(event) => updateDraft('benefits', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Eligibility scope<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.eligibility_scope} onChange={(event) => updateDraft('eligibility_scope', event.target.value as OpportunityDraft['eligibility_scope'])}>{(['UNSPECIFIED', 'ETHIOPIA_ONLY', 'ETHIOPIA_AND_OTHERS', 'OTHER_NATIONALITIES'] as const).map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Eligible nationalities (ISO codes, comma separated)<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.eligible_nationalities} onChange={(event) => updateDraft('eligible_nationalities', event.target.value)} placeholder="ET, KE" /></label>
          <label className="text-sm font-medium text-gray-700">Excluded nationalities (ISO codes)<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.excluded_nationalities} onChange={(event) => updateDraft('excluded_nationalities', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Eligibility notes<textarea rows={2} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.eligibility_notes} onChange={(event) => updateDraft('eligibility_notes', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Required documents (one per line)<textarea rows={2} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.documents_required} onChange={(event) => updateDraft('documents_required', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Required skills (one per line)<textarea rows={2} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.required_skills} onChange={(event) => updateDraft('required_skills', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Employment type<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.employment_type} onChange={(event) => updateDraft('employment_type', event.target.value as OpportunityDraft['employment_type'])}>{(['UNKNOWN', 'FULL_TIME', 'PART_TIME', 'CONTRACT', 'TEMPORARY', 'OTHER'] as const).map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Work mode<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.work_mode} onChange={(event) => updateDraft('work_mode', event.target.value as OpportunityDraft['work_mode'])}>{(['UNKNOWN', 'ON_SITE', 'HYBRID', 'REMOTE'] as const).map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Compensation status<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.compensation_status} onChange={(event) => updateDraft('compensation_status', event.target.value as OpportunityDraft['compensation_status'])}>{(['UNKNOWN', 'PAID', 'UNPAID'] as const).map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Compensation amount<input type="number" min="0" step="0.01" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.compensation_amount} onChange={(event) => updateDraft('compensation_amount', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Currency<input maxLength={3} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.compensation_currency} onChange={(event) => updateDraft('compensation_currency', event.target.value.toUpperCase())} /></label>
          <label className="text-sm font-medium text-gray-700">Compensation period<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.compensation_period} onChange={(event) => updateDraft('compensation_period', event.target.value as OpportunityDraft['compensation_period'])}><option value="">Not specified</option>{(['HOURLY', 'MONTHLY', 'ANNUAL', 'PROJECT', 'OTHER'] as const).map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Duration<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.duration} onChange={(event) => updateDraft('duration', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Experience requirement<textarea rows={2} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.experience_requirement} onChange={(event) => updateDraft('experience_requirement', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Minimum experience (years)<input type="number" min={0} max={80} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.minimum_experience_years} onChange={(event) => updateDraft('minimum_experience_years', event.target.value)} /></label>
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.is_featured} onChange={(event) => updateDraft('is_featured', event.target.checked)} />Featured opportunity</label>
          <div className="flex flex-wrap gap-3 md:col-span-2">
            <Button type="submit" isLoading={saving}>{editing ? 'Save changes' : 'Create opportunity'}</Button>
            {editing && <Button type="button" variant="outline" onClick={() => { setEditing(null); setDraft(EMPTY_DRAFT); }}>Cancel edit</Button>}
          </div>
        </form>
      </AdminPanel>
    </div>
  );
}
