'use client';

import { FormEvent, useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import {
  AdminCollectionRunApiRecord,
  AdminOpportunitySourceApiRecord,
  AdminOpportunitySourceRecordApiRecord,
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

type SourceDraft = {
  name: string;
  organization: string;
  base_url: string;
  source_type: AdminOpportunitySourceApiRecord['source_type'];
  collection_method: AdminOpportunitySourceApiRecord['collection_method'];
  terms_url: string;
  robots_url: string;
  collection_config: string;
  collection_interval_hours: string;
  is_active: boolean;
};

const EMPTY_SOURCE: SourceDraft = {
  name: '',
  organization: '',
  base_url: '',
  source_type: 'ORGANIZATION',
  collection_method: 'RSS',
  terms_url: '',
  robots_url: '',
  collection_config: '{\n  "target": "opportunity"\n}',
  collection_interval_hours: '24',
  is_active: false,
};

async function getAllSources(search: string) {
  const allSources: AdminOpportunitySourceApiRecord[] = [];
  let page = 1;
  let hasNextPage = true;
  while (hasNextPage) {
    const response = await api.admin.sources({
      page,
      search: search || undefined,
    });
    allSources.push(...response.results);
    hasNextPage = Boolean(response.next);
    page += 1;
  }
  return allSources;
}

function formatTime(value: string | null) {
  if (!value) return 'Never';
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' }).format(date);
}

function sourceDraft(source?: AdminOpportunitySourceApiRecord): SourceDraft {
  if (!source) return EMPTY_SOURCE;
  return {
    name: source.name,
    organization: source.organization,
    base_url: source.base_url,
    source_type: source.source_type,
    collection_method: source.collection_method,
    terms_url: source.terms_url,
    robots_url: source.robots_url,
    collection_config: JSON.stringify(source.collection_config, null, 2),
    collection_interval_hours: String(source.collection_interval_hours),
    is_active: source.is_active,
  };
}

export function AdminSourcePanel() {
  const [sources, setSources] = useState<AdminOpportunitySourceApiRecord[]>([]);
  const [runs, setRuns] = useState<{
    results: AdminCollectionRunApiRecord[];
    count: number;
    next: string | null;
    previous: string | null;
  } | null>(null);
  const [records, setRecords] = useState<{
    results: AdminOpportunitySourceRecordApiRecord[];
    count: number;
    next: string | null;
    previous: string | null;
  } | null>(null);
  const [sourceFilter, setSourceFilter] = useState('');
  const [runStatus, setRunStatus] = useState('');
  const [search, setSearch] = useState('');
  const [runPage, setRunPage] = useState(1);
  const [recordPage, setRecordPage] = useState(1);
  const [editing, setEditing] = useState<AdminOpportunitySourceApiRecord | null>(null);
  const [draft, setDraft] = useState<SourceDraft>(EMPTY_SOURCE);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [collecting, setCollecting] = useState('');
  const [retry, setRetry] = useState(0);
  const [error, setError] = useState('');
  const [formError, setFormError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    Promise.all([
      getAllSources(search),
      api.admin.collectionRuns({
        page: runPage,
        source: sourceFilter || undefined,
        status: runStatus
          ? runStatus as AdminCollectionRunApiRecord['status']
          : undefined,
      }),
      api.admin.sourceRecords({ page: recordPage, source: sourceFilter || undefined }),
    ])
      .then(([sourceResult, runResult, recordResult]) => {
        if (!active) return;
        setSources(sourceResult);
        setRuns(runResult);
        setRecords(recordResult);
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Source management data could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [recordPage, retry, runPage, runStatus, search, sourceFilter]);

  const setField = <K extends keyof SourceDraft>(key: K, value: SourceDraft[K]) => {
    setDraft((current) => ({ ...current, [key]: value }));
  };

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setFormError('');
    setNotice('');
    let collectionConfig: Record<string, unknown>;
    try {
      const parsed: unknown = JSON.parse(draft.collection_config);
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        throw new Error('Collector configuration must be a JSON object.');
      }
      collectionConfig = parsed as Record<string, unknown>;
    } catch (parseError: unknown) {
      setFormError(parseError instanceof Error ? parseError.message : 'Enter a valid JSON object.');
      setSaving(false);
      return;
    }

    const payload = {
      name: draft.name,
      organization: draft.organization,
      base_url: draft.base_url,
      source_type: draft.source_type,
      collection_method: draft.collection_method,
      terms_url: draft.terms_url,
      robots_url: draft.robots_url,
      collection_config: collectionConfig,
      collection_interval_hours: Number(draft.collection_interval_hours),
      is_active: draft.is_active,
    };
    try {
      if (editing) {
        await api.admin.updateSource(editing.id, payload);
        setNotice('Official source updated.');
      } else {
        await api.admin.createSource(payload);
        setNotice('Official source registered.');
      }
      setEditing(null);
      setDraft(EMPTY_SOURCE);
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setFormError(getApiErrorMessage(requestError, 'The official source could not be saved.'));
    } finally {
      setSaving(false);
    }
  };

  const collect = async (source: AdminOpportunitySourceApiRecord) => {
    setCollecting(source.id);
    setError('');
    setNotice('');
    try {
      const run = await api.admin.collectSource(source.id);
      setNotice(`Collection ${run.status.toLowerCase()}: ${run.records_seen} seen, ${run.records_created} created, ${run.error_count} errors.`);
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Manual collection could not start.'));
    } finally {
      setCollecting('');
    }
  };

  const toggleSource = async (source: AdminOpportunitySourceApiRecord) => {
    setError('');
    setNotice('');
    try {
      await api.admin.updateSource(source.id, { is_active: !source.is_active });
      setNotice(source.is_active ? 'Source disabled.' : 'Source enabled.');
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Source status could not be changed.'));
    }
  };

  const moderate = async (
    record: AdminOpportunitySourceRecordApiRecord,
    action: 'verify' | 'reject' | 'needs-review'
  ) => {
    setError('');
    setNotice('');
    try {
      await api.admin.moderateSourceRecord(record.id, action);
      const actionLabel = action === 'verify' ? 'verified' : action === 'reject' ? 'rejected' : 'returned for review';
      setNotice(`Record ${actionLabel}.`);
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Source record moderation failed.'));
    }
  };

  return (
    <div className="space-y-5">
      <AdminPanel>
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">Official source management</h2>
            <p className="mt-1 text-sm text-gray-600">Enable sources, launch the configured collector, and inspect health and failures.</p>
          </div>
          <Button onClick={() => { setEditing(null); setDraft(EMPTY_SOURCE); setFormError(''); }}>Add source</Button>
        </div>
        <div className="mb-4 grid gap-3 sm:grid-cols-3">
          <label className="text-sm font-medium text-gray-700">Search sources<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={search} onChange={(event) => { setLoading(true); setSearch(event.target.value); }} placeholder="Name, organization, URL" /></label>
          <label className="text-sm font-medium text-gray-700">Source filter<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={sourceFilter} onChange={(event) => { setLoading(true); setRunPage(1); setRecordPage(1); setSourceFilter(event.target.value); }}><option value="">All sources</option>{sources.map((source) => <option key={source.id} value={source.id}>{source.name}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Collection status<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={runStatus} onChange={(event) => { setLoading(true); setRunPage(1); setRunStatus(event.target.value); }}><option value="">All runs</option>{(['FAILED', 'PARTIAL', 'SUCCEEDED', 'RUNNING', 'CANCELLED'] as const).map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
        </div>
        {notice && <AdminNotice>{notice}</AdminNotice>}
        {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
        {loading ? <AdminLoading label="Loading sources and collection history…" /> : error && !sources.length ? <AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} /> : !sources.length ? <AdminEmpty label="No official sources are registered." /> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-sm">
              <thead className="border-b border-gray-200 text-xs uppercase text-gray-500"><tr><th className="py-3 pr-4">Source / health</th><th className="py-3 pr-4">Collection</th><th className="py-3 pr-4">Last success / failure</th><th className="py-3">Actions</th></tr></thead>
              <tbody className="divide-y divide-gray-100">
                {sources.map((source) => (
                  <tr key={source.id} className="align-top">
                    <td className="py-4 pr-4">
                      <p className="font-semibold text-gray-900">{source.name}</p>
                      <p className="text-gray-600">{source.organization}</p>
                      <a className="break-all text-xs text-brand-navy underline" href={source.base_url} target="_blank" rel="noreferrer">{source.base_url}</a>
                      <p className="mt-1 text-xs text-gray-500">{source.is_active ? 'Enabled' : 'Disabled'} · {source.reliability_status}</p>
                    </td>
                    <td className="py-4 pr-4">
                      <p>{source.collection_method} · every {source.collection_interval_hours}h</p>
                      <p className="text-xs text-gray-500">{source.source_type}</p>
                    </td>
                    <td className="py-4 pr-4">
                      <p>Success: {formatTime(source.last_success_at)}</p>
                      <p>Failure: {formatTime(source.last_failure_at)}</p>
                      {source.last_error_message && <p className="mt-1 max-w-xs text-xs text-red-700">{source.last_error_code}: {source.last_error_message}</p>}
                    </td>
                    <td className="py-4">
                      <div className="flex flex-wrap gap-2">
                        <Button size="sm" variant="outline" onClick={() => { setEditing(source); setDraft(sourceDraft(source)); setFormError(''); }}>Edit</Button>
                        <Button size="sm" variant="outline" onClick={() => void toggleSource(source)}>{source.is_active ? 'Disable' : 'Enable'}</Button>
                        <Button size="sm" disabled={!source.is_active || collecting === source.id} isLoading={collecting === source.id} onClick={() => void collect(source)}>Collect now</Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AdminPanel>

      <AdminPanel>
        <h3 className="text-lg font-semibold text-gray-900">{editing ? 'Edit official source' : 'Register official source'}</h3>
        <p className="mb-4 mt-1 text-sm text-gray-600">Collector configuration is stored as a JSON object. A target of <code>opportunity</code> uses the opportunity collector; other targets use the scholarship collector.</p>
        {formError && <p className="mb-3 text-sm text-red-700" role="alert">{formError}</p>}
        <form className="grid gap-4 md:grid-cols-2" onSubmit={(event) => void save(event)}>
          <label className="text-sm font-medium text-gray-700">Source name<input required maxLength={200} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.name} onChange={(event) => setField('name', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Organization<input required maxLength={200} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.organization} onChange={(event) => setField('organization', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700 md:col-span-2">Official source URL<input required type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.base_url} onChange={(event) => setField('base_url', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Source type<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.source_type} onChange={(event) => setField('source_type', event.target.value as SourceDraft['source_type'])}>{(['OFFICIAL_PROVIDER', 'UNIVERSITY', 'GOVERNMENT', 'ORGANIZATION', 'RSS', 'API'] as const).map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Collection method<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.collection_method} onChange={(event) => setField('collection_method', event.target.value as SourceDraft['collection_method'])}>{(['API', 'RSS', 'STRUCTURED_DATA', 'PERMITTED_HTML'] as const).map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Terms URL<input type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.terms_url} onChange={(event) => setField('terms_url', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Robots URL<input type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.robots_url} onChange={(event) => setField('robots_url', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Collection interval (hours)<input required type="number" min={1} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.collection_interval_hours} onChange={(event) => setField('collection_interval_hours', event.target.value)} /></label>
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.is_active} onChange={(event) => setField('is_active', event.target.checked)} />Enable source for scheduled collection</label>
          <label className="text-sm font-medium text-gray-700 md:col-span-2">Collector configuration JSON<textarea required rows={7} spellCheck={false} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 font-mono text-xs" value={draft.collection_config} onChange={(event) => setField('collection_config', event.target.value)} /></label>
          <div className="flex flex-wrap gap-3 md:col-span-2">
            <Button type="submit" isLoading={saving}>{editing ? 'Save source' : 'Register source'}</Button>
            {editing && <Button type="button" variant="outline" onClick={() => { setEditing(null); setDraft(EMPTY_SOURCE); }}>Cancel edit</Button>}
          </div>
        </form>
      </AdminPanel>

      <AdminPanel>
        <h3 className="mb-4 text-lg font-semibold text-gray-900">Collection history and failed jobs</h3>
        {loading ? <AdminLoading label="Loading collection runs…" /> : !runs?.results.length ? <AdminEmpty label="No collection runs found for these filters." /> : (
          <div className="space-y-3">
            {runs.results.map((run) => (
              <article key={run.id} className="rounded-lg border border-gray-200 p-4">
                <div className="flex flex-wrap justify-between gap-2">
                  <div><h4 className="font-semibold text-gray-900">{run.source_name} · {run.status}</h4><p className="text-sm text-gray-600">{run.trigger_type} · Started {formatTime(run.started_at)} · Finished {formatTime(run.finished_at)}</p></div>
                  <p className="text-sm text-gray-700">{run.records_seen} seen · {run.records_created} created · {run.records_updated} updated · {run.error_count} errors</p>
                </div>
                {run.error_count > 0 && <details className="mt-3"><summary className="cursor-pointer text-sm font-medium text-red-700">View failed collection details</summary><pre className="mt-2 overflow-x-auto rounded bg-gray-50 p-3 text-xs text-gray-700">{JSON.stringify(run.error_summary, null, 2)}</pre></details>}
              </article>
            ))}
            <div className="flex items-center justify-between pt-2"><Button variant="outline" disabled={!runs.previous} onClick={() => { setLoading(true); setRunPage((value) => Math.max(1, value - 1)); }}>Previous</Button><span className="text-sm text-gray-600">Page {runPage} · {runs.count} runs</span><Button variant="outline" disabled={!runs.next} onClick={() => { setLoading(true); setRunPage((value) => value + 1); }}>Next</Button></div>
          </div>
        )}
      </AdminPanel>

      <AdminPanel>
        <h3 className="mb-4 text-lg font-semibold text-gray-900">Collected source records</h3>
        {loading ? <AdminLoading label="Loading collected records…" /> : !records?.results.length ? <AdminEmpty label="No source records found." /> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[800px] text-left text-sm">
              <thead className="border-b border-gray-200 text-xs uppercase text-gray-500"><tr><th className="py-3 pr-4">Record</th><th className="py-3 pr-4">Source / type</th><th className="py-3 pr-4">Deadline / verification</th><th className="py-3">Review actions</th></tr></thead>
              <tbody className="divide-y divide-gray-100">
                {records.results.map((record) => (
                  <tr key={record.id} className="align-top">
                    <td className="py-4 pr-4"><p className="font-medium text-gray-900">{record.source_title}</p><a className="text-brand-navy underline" href={record.official_source_url} target="_blank" rel="noreferrer">Official source</a>{record.official_application_url && <a className="ml-3 text-brand-navy underline" href={record.official_application_url} target="_blank" rel="noreferrer">Application link</a>}</td>
                    <td className="py-4 pr-4">{record.source_name}<br /><span className="text-gray-500">{record.record_kind} · {record.source_status}</span></td>
                    <td className="py-4 pr-4">{record.normalized_deadline || 'No deadline'}<br /><span className="text-gray-500">{record.verification_status}</span>{record.verified_by_name && <p className="text-xs text-gray-500">Verified by {record.verified_by_name}</p>}</td>
                    <td className="py-4"><div className="flex flex-wrap gap-2"><Button size="sm" onClick={() => void moderate(record, 'verify')} disabled={record.verification_status === 'VERIFIED'}>Verify</Button><Button size="sm" variant="outline" onClick={() => void moderate(record, 'needs-review')}>Needs review</Button><Button size="sm" variant="outline" onClick={() => void moderate(record, 'reject')} disabled={record.verification_status === 'REJECTED'}>Reject</Button></div></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-4 flex items-center justify-between"><Button variant="outline" disabled={!records.previous} onClick={() => { setLoading(true); setRecordPage((value) => Math.max(1, value - 1)); }}>Previous</Button><span className="text-sm text-gray-600">Page {recordPage} · {records.count} records</span><Button variant="outline" disabled={!records.next} onClick={() => { setLoading(true); setRecordPage((value) => value + 1); }}>Next</Button></div>
          </div>
        )}
      </AdminPanel>
    </div>
  );
}
