'use client';

import { FormEvent, useEffect, useMemo, useState } from 'react';
import { Button } from '@/components/ui/Button';
import {
  TelegramExtractedOpportunityData,
  TelegramSubmissionApiRecord,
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

const CATEGORIES: NonNullable<TelegramExtractedOpportunityData['category']>[] = [
  'SCHOLARSHIP',
  'JOB',
  'INTERNSHIP',
  'FELLOWSHIP',
  'RESEARCH_GRANT',
  'GRANT',
  'TRAINING',
  'COMPETITION',
  'EXCHANGE_PROGRAM',
  'CONFERENCE',
  'VOLUNTEERING',
  'OTHER',
];

const EMPTY_EXTRACTED: TelegramExtractedOpportunityData = {
  title: null,
  category: null,
  organization: null,
  country: null,
  audience: null,
  benefits: null,
  eligibility: null,
  application_deadline: null,
  application_url: null,
  description: null,
  required_documents: null,
};

function label(value: string) {
  return value.replaceAll('_', ' ').toLocaleLowerCase().replace(/(^|\s)\S/g, (letter) => letter.toLocaleUpperCase());
}

function dateLabel(value: string | null) {
  if (!value) return 'Unknown';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime())
    ? value
    : new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' }).format(parsed);
}

function initialExtracted(record: TelegramSubmissionApiRecord): TelegramExtractedOpportunityData {
  return { ...EMPTY_EXTRACTED, ...record.extracted_data };
}

export function AdminTelegramSubmissionsPanel() {
  const [records, setRecords] = useState<TelegramSubmissionApiRecord[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState('');
  const [search, setSearch] = useState('');
  const [verificationFilter, setVerificationFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [retry, setRetry] = useState(0);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [reason, setReason] = useState('');
  const [extractionEditor, setExtractionEditor] = useState<{
    id: string;
    data: TelegramExtractedOpportunityData;
  } | null>(null);
  const [verificationEditor, setVerificationEditor] = useState<{
    id: string;
    sourceUrl: string;
    applicationUrl: string;
  } | null>(null);

  useEffect(() => {
    let active = true;
    api.admin.telegramSubmissions({
      page,
      search: search || undefined,
      status: statusFilter
        ? statusFilter as TelegramSubmissionApiRecord['status']
        : undefined,
      verification_status: verificationFilter
        ? verificationFilter as TelegramSubmissionApiRecord['verification_status']
        : undefined,
    })
      .then((response) => {
        if (!active) return;
        setRecords(response.results);
        setCount(response.count);
        setSelectedId((current) => (
          response.results.some((item) => item.id === current)
            ? current
            : response.results[0]?.id ?? ''
        ));
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Telegram submissions could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, retry, search, statusFilter, verificationFilter]);

  const selected = useMemo(
    () => records.find((item) => item.id === selectedId) ?? null,
    [records, selectedId],
  );
  const extracted = selected && extractionEditor?.id === selected.id
    ? extractionEditor.data
    : selected
      ? initialExtracted(selected)
      : EMPTY_EXTRACTED;
  const officialSourceUrl = selected && verificationEditor?.id === selected.id
    ? verificationEditor.sourceUrl
    : selected?.official_source_url ?? '';
  const officialApplicationUrl = selected && verificationEditor?.id === selected.id
    ? verificationEditor.applicationUrl
    : selected?.official_application_url || selected?.extracted_data.application_url || '';

  const setOfficialSourceUrl = (value: string) => {
    if (!selected) return;
    setVerificationEditor({
      id: selected.id,
      sourceUrl: value,
      applicationUrl: officialApplicationUrl,
    });
  };
  const setOfficialApplicationUrl = (value: string) => {
    if (!selected) return;
    setVerificationEditor({
      id: selected.id,
      sourceUrl: officialSourceUrl,
      applicationUrl: value,
    });
  };
  const refresh = () => {
    setLoading(true);
    setRetry((current) => current + 1);
  };

  const runAction = async (
    action: string,
    operation: () => Promise<TelegramSubmissionApiRecord>,
    successMessage: string,
  ) => {
    if (!selected) return;
    setBusy(action);
    setError('');
    setNotice('');
    try {
      const updated = await operation();
      setRecords((current) => current.map((item) => item.id === updated.id ? updated : item));
      setExtractionEditor({ id: updated.id, data: initialExtracted(updated) });
      setVerificationEditor({
        id: updated.id,
        sourceUrl: updated.official_source_url,
        applicationUrl: updated.official_application_url || updated.extracted_data.application_url || '',
      });
      if (action === 'search' && updated.processing_status === 'FAILED') {
        setError(updated.last_processing_error || 'Official-source search failed.');
      } else {
        setNotice(successMessage);
      }
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'The Telegram submission action failed.'));
    } finally {
      setBusy('');
    }
  };

  const setField = <K extends keyof TelegramExtractedOpportunityData>(
    key: K,
    value: TelegramExtractedOpportunityData[K],
  ) => {
    if (!selected) return;
    setExtractionEditor({
      id: selected.id,
      data: { ...extracted, [key]: value },
    });
  };

  const saveExtracted = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selected) return;
    await runAction(
      'save',
      () => api.admin.updateTelegramSubmission(selected.id, {
        extracted_data: {
          ...extracted,
          required_documents: extracted.required_documents?.filter(Boolean) ?? null,
        },
      }),
      'Extracted details saved. Retry search before verifying.',
    );
  };

  const retrySearch = () => runAction(
    'search',
    () => api.admin.retryTelegramSubmissionSearch(selected!.id),
    'Official-source search completed.',
  );

  const verify = () => runAction(
    'verify',
    () => api.admin.verifyTelegramSubmission(selected!.id, {
      official_source_url: officialSourceUrl.trim(),
      official_application_url: officialApplicationUrl.trim(),
    }),
    'Official source verified. The submission is ready for approval.',
  );

  const reject = () => runAction(
    'reject',
    () => api.admin.rejectTelegramSubmission(selected!.id, reason),
    'Telegram submission rejected.',
  );

  const approve = () => runAction(
    'approve',
    () => api.admin.approveTelegramSubmission(selected!.id),
    'Approved into the existing opportunity catalogue as an unpublished draft.',
  );

  const publish = () => runAction(
    'publish',
    () => api.admin.publishTelegramSubmission(selected!.id),
    'Opportunity published in the existing public catalogue.',
  );

  const finalized = selected
    ? ['PUBLISHED', 'REJECTED', 'DISMISSED'].includes(selected.status)
    : true;

  return (
    <AdminPanel>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-gray-900">Telegram Submissions</h2>
          <p className="mt-1 text-sm text-gray-600">
            Review channel posts, compare official search results, and publish only after administrator verification.
          </p>
        </div>
        <Button variant="outline" onClick={refresh} isLoading={loading}>Refresh</Button>
      </div>

      {notice && <AdminNotice>{notice}</AdminNotice>}
      {error && <AdminError message={error} onRetry={refresh} />}

      <div className="mb-5 grid gap-3 sm:grid-cols-3">
        <label className="text-sm font-medium text-gray-700">
          Search
          <input
            className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
            value={search}
            onChange={(event) => {
              setLoading(true);
              setPage(1);
              setSearch(event.target.value);
            }}
            placeholder="Search post text"
          />
        </label>
        <label className="text-sm font-medium text-gray-700">
          Verification
          <select
            className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
            value={verificationFilter}
            onChange={(event) => {
              setLoading(true);
              setPage(1);
              setVerificationFilter(event.target.value);
            }}
          >
            <option value="">All verification states</option>
            {['NEEDS_REVIEW', 'UNVERIFIED', 'VERIFIED', 'DUPLICATE', 'EXPIRED', 'SOURCE_UNAVAILABLE'].map((status) => (
              <option key={status} value={status}>{label(status)}</option>
            ))}
          </select>
        </label>
        <label className="text-sm font-medium text-gray-700">
          Workflow
          <select
            className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2"
            value={statusFilter}
            onChange={(event) => {
              setLoading(true);
              setPage(1);
              setStatusFilter(event.target.value);
            }}
          >
            <option value="">All workflow states</option>
            {['PENDING', 'REVIEWED', 'APPROVED', 'PUBLISHED', 'REJECTED', 'DISMISSED'].map((status) => (
              <option key={status} value={status}>{label(status)}</option>
            ))}
          </select>
        </label>
      </div>

      {loading ? (
        <AdminLoading label="Loading Telegram submissions…" />
      ) : records.length === 0 ? (
        <AdminEmpty label="No Telegram submissions match these filters." />
      ) : (
        <div className="grid gap-5 lg:grid-cols-[minmax(16rem,0.8fr)_minmax(0,2fr)]">
          <section aria-label="Telegram submission list" className="space-y-2">
            {records.map((record) => (
              <button
                key={record.id}
                type="button"
                className={`w-full rounded-xl border p-3 text-left ${
                  selectedId === record.id
                    ? 'border-brand-navy bg-blue-50'
                    : 'border-gray-200 hover:bg-gray-50'
                }`}
                onClick={() => setSelectedId(record.id)}
              >
                <span className="block truncate font-semibold text-gray-900">
                  {record.extracted_data.title || 'Untitled Telegram post'}
                </span>
                <span className="mt-1 block text-xs text-gray-600">
                  @{record.channel_username} · {label(record.verification_status)}
                </span>
                <span className="mt-1 block text-xs text-gray-500">
                  Received {dateLabel(record.created_at)}
                </span>
              </button>
            ))}
            <div className="flex items-center justify-between pt-2 text-sm text-gray-600">
              <span>{count.toLocaleString()} submissions</span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page <= 1}
                  onClick={() => setPage((current) => current - 1)}
                >Previous</Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page * 20 >= count}
                  onClick={() => setPage((current) => current + 1)}
                >Next</Button>
              </div>
            </div>
          </section>

          {selected && (
            <section aria-label="Selected Telegram submission" className="min-w-0 space-y-5">
              <div className="rounded-xl border border-gray-200 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h3 className="font-semibold text-gray-900">
                      {selected.extracted_data.title || 'Untitled Telegram post'}
                    </h3>
                    <p className="mt-1 text-sm text-gray-600">
                      Workflow: {label(selected.status)} · Verification: {label(selected.verification_status)} · Processing: {label(selected.processing_status)}
                    </p>
                  </div>
                  <a
                    className="text-sm font-semibold text-blue-700 underline"
                    href={selected.announcement_url}
                    target="_blank"
                    rel="noreferrer"
                  >Open original Telegram post</a>
                </div>
                <pre className="mt-4 max-h-64 overflow-auto whitespace-pre-wrap rounded-lg bg-gray-50 p-3 text-sm text-gray-800">
                  {selected.message_text || 'No text or caption; this post contains an attachment.'}
                </pre>
                {!!selected.message_metadata.forwarded_from?.channel_username && (
                  <p className="mt-2 text-xs text-gray-600">
                    Forwarded from @{selected.message_metadata.forwarded_from.channel_username}
                    {selected.message_metadata.forwarded_from.message_id
                      ? ` · message ${selected.message_metadata.forwarded_from.message_id}`
                      : ''}
                  </p>
                )}
                {!!selected.message_metadata.attachments?.length && (
                  <p className="mt-2 text-xs text-gray-600">
                    Attachments recorded: {selected.message_metadata.attachments.map((item) => item.type).join(', ')}.
                    File contents are not downloaded.
                  </p>
                )}
                {selected.last_processing_error && (
                  <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-800" role="alert">
                    Search/processing error: {selected.last_processing_error}
                  </p>
                )}
              </div>

              {selected.missing_information.length > 0 && (
                <AdminNotice>
                  Missing information: {selected.missing_information.map(label).join(', ')}. Fill only facts confirmed by the source.
                </AdminNotice>
              )}
              {(selected.duplicate_opportunity_title || selected.duplicate_scholarship_title) && (
                <AdminNotice>
                  Possible duplicate of {selected.duplicate_opportunity_title || selected.duplicate_scholarship_title}.
                </AdminNotice>
              )}

              <form className="rounded-xl border border-gray-200 p-4" onSubmit={saveExtracted}>
                <h3 className="mb-3 font-semibold text-gray-900">Extracted details</h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="text-sm font-medium text-gray-700">
                    Title
                    <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={extracted.title ?? ''} maxLength={300} onChange={(event) => setField('title', event.target.value || null)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700">
                    Category
                    <select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={extracted.category ?? ''} onChange={(event) => setField('category', event.target.value ? event.target.value as TelegramExtractedOpportunityData['category'] : null)}>
                      <option value="">Unknown</option>
                      {CATEGORIES.map((category) => <option key={category} value={category}>{label(category)}</option>)}
                    </select>
                  </label>
                  <label className="text-sm font-medium text-gray-700">
                    Organization / provider
                    <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={extracted.organization ?? ''} maxLength={300} onChange={(event) => setField('organization', event.target.value || null)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700">
                    Country / eligible countries
                    <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={extracted.country ?? ''} onChange={(event) => setField('country', event.target.value || null)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700">
                    Target audience / study level
                    <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={extracted.audience ?? ''} onChange={(event) => setField('audience', event.target.value || null)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700">
                    Deadline
                    <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" type="date" value={extracted.application_deadline ?? ''} onChange={(event) => setField('application_deadline', event.target.value || null)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700">
                    Benefits / funding
                    <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={extracted.benefits ?? ''} onChange={(event) => setField('benefits', event.target.value || null)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700">
                    Application URL
                    <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" type="url" value={extracted.application_url ?? ''} onChange={(event) => setField('application_url', event.target.value || null)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700 sm:col-span-2">
                    Eligibility requirements
                    <textarea className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" rows={3} value={extracted.eligibility ?? ''} onChange={(event) => setField('eligibility', event.target.value || null)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700 sm:col-span-2">
                    Required documents (one per line)
                    <textarea className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" rows={2} value={extracted.required_documents?.join('\n') ?? ''} onChange={(event) => setField('required_documents', event.target.value ? event.target.value.split('\n').map((item) => item.trim()).filter(Boolean) : null)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700 sm:col-span-2">
                    Description
                    <textarea className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" rows={5} value={extracted.description ?? ''} onChange={(event) => setField('description', event.target.value || null)} />
                  </label>
                </div>
                <Button className="mt-4" type="submit" isLoading={busy === 'save'} disabled={finalized || busy !== ''}>
                  Save extracted details
                </Button>
              </form>

              <div className="rounded-xl border border-gray-200 p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h3 className="font-semibold text-gray-900">Official-source search evidence</h3>
                  <Button
                    variant="outline"
                    isLoading={busy === 'search'}
                    disabled={finalized || busy !== ''}
                    onClick={retrySearch}
                  >Retry official search</Button>
                </div>
                {selected.verification_evidence.length === 0 ? (
                  <p className="mt-3 text-sm text-gray-600">No search results are stored yet.</p>
                ) : (
                  <ul className="mt-3 space-y-3">
                    {selected.verification_evidence.map((item, index) => (
                      <li key={`${item.url ?? 'evidence'}-${index}`} className="rounded-lg bg-gray-50 p-3">
                        {item.url ? (
                          <a className="font-semibold text-blue-700 underline" href={item.url} target="_blank" rel="noreferrer">
                            {item.title || item.url}
                          </a>
                        ) : (
                          <p className="font-semibold text-gray-900">{item.type || 'Verification evidence'}</p>
                        )}
                        {item.snippet && <p className="mt-1 text-sm text-gray-700">{item.snippet}</p>}
                        {item.registered_source_name && (
                          <p className="mt-1 text-xs text-green-800">Matches active source: {item.registered_source_name}</p>
                        )}
                        {item.field_comparisons && (
                          <p className="mt-1 text-xs text-gray-600">
                            Search-snippet comparison: {Object.entries(item.field_comparisons).map(([field, result]) => `${label(field)}: ${label(result)}`).join(' · ')}
                          </p>
                        )}
                        {item.url && (
                          <Button
                            className="mt-2"
                            size="sm"
                            variant="outline"
                            onClick={() => setOfficialSourceUrl(item.url || '')}
                          >Use as official source</Button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
                <p className="mt-3 text-xs text-gray-600">
                  Search snippets are leads, not proof. Open the provider page and confirm the facts. Verification requires an active matching source in Sources &amp; collection.
                </p>
              </div>

              <div className="rounded-xl border border-gray-200 p-4">
                <h3 className="font-semibold text-gray-900">Admin verification</h3>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <label className="text-sm font-medium text-gray-700">
                    Official provider page
                    <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" type="url" value={officialSourceUrl} onChange={(event) => setOfficialSourceUrl(event.target.value)} />
                  </label>
                  <label className="text-sm font-medium text-gray-700">
                    Official application URL
                    <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" type="url" value={officialApplicationUrl} onChange={(event) => setOfficialApplicationUrl(event.target.value)} />
                  </label>
                </div>
                <p className="mt-2 text-xs text-gray-600">
                  The provider domain must already be registered and active. Telegram and third-party posts cannot be used as official evidence.
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button
                    isLoading={busy === 'verify'}
                    disabled={finalized || selected.verification_status === 'DUPLICATE' || selected.processing_status !== 'SUCCEEDED' || busy !== ''}
                    onClick={verify}
                  >Verify official source</Button>
                  <Button
                    variant="outline"
                    isLoading={busy === 'approve'}
                    disabled={finalized || selected.status !== 'REVIEWED' || selected.verification_status !== 'VERIFIED' || busy !== ''}
                    onClick={approve}
                  >Approve as draft</Button>
                  <Button
                    variant="outline"
                    isLoading={busy === 'publish'}
                    disabled={selected.status !== 'APPROVED' || busy !== ''}
                    onClick={publish}
                  >Publish</Button>
                </div>
              </div>

              <div className="rounded-xl border border-gray-200 p-4">
                <h3 className="font-semibold text-gray-900">Reject submission</h3>
                <label className="mt-2 block text-sm font-medium text-gray-700">
                  Reason (optional)
                  <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={reason} maxLength={1000} onChange={(event) => setReason(event.target.value)} />
                </label>
                <Button
                  className="mt-3"
                  variant="outline"
                  isLoading={busy === 'reject'}
                  disabled={finalized || busy !== ''}
                  onClick={reject}
                >Reject</Button>
              </div>

              <div className="rounded-xl border border-gray-200 p-4">
                <h3 className="font-semibold text-gray-900">Processing history</h3>
                {selected.events.length === 0 ? (
                  <p className="mt-2 text-sm text-gray-600">No history recorded.</p>
                ) : (
                  <ol className="mt-3 space-y-2">
                    {selected.events.map((event) => (
                      <li key={event.id} className="border-l-2 border-brand-gold pl-3 text-sm">
                        <p className="font-medium text-gray-900">{label(event.action)}</p>
                        <p className="text-xs text-gray-600">
                          {dateLabel(event.created_at)} · {event.actor_name || event.actor_email || 'System'}
                        </p>
                        {Object.keys(event.details).length > 0 && (
                          <details className="mt-1 text-xs text-gray-600">
                            <summary className="cursor-pointer">Details</summary>
                            <pre className="mt-1 whitespace-pre-wrap">{JSON.stringify(event.details, null, 2)}</pre>
                          </details>
                        )}
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            </section>
          )}
        </div>
      )}
    </AdminPanel>
  );
}
