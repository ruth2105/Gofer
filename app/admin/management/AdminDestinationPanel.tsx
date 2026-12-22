'use client';

import { FormEvent, useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import {
  DestinationApiRecord,
  PaginatedResponse,
  api,
} from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import {
  AdminEmpty,
  AdminError,
  AdminLoading,
  AdminPanel,
} from './AdminManagementPrimitives';

type DestinationDraft = {
  name: string;
  description: string;
  flag_emoji: string;
  primary_language: string;
  average_tuition_fee: string;
  average_living_cost: string;
  work_while_studying: boolean;
  work_hours_per_week: string;
  post_study_work_visa: boolean;
  post_study_work_duration: string;
  english_required: boolean;
  official_education_website: string;
  embassy_website: string;
  is_popular: boolean;
  is_featured: boolean;
};

const EMPTY_DRAFT: DestinationDraft = {
  name: '',
  description: '',
  flag_emoji: '',
  primary_language: '',
  average_tuition_fee: '0',
  average_living_cost: '0',
  work_while_studying: false,
  work_hours_per_week: '0',
  post_study_work_visa: false,
  post_study_work_duration: '',
  english_required: true,
  official_education_website: '',
  embassy_website: '',
  is_popular: false,
  is_featured: false,
};

export function AdminDestinationPanel() {
  const [results, setResults] = useState<PaginatedResponse<DestinationApiRecord> | null>(null);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState<DestinationApiRecord | null>(null);
  const [draft, setDraft] = useState<DestinationDraft>(EMPTY_DRAFT);
  const [error, setError] = useState('');
  const [formError, setFormError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    api.admin.destinations({ page, search: search || undefined })
      .then((response) => {
        if (!active) return;
        setResults(response);
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) setError(getApiErrorMessage(requestError, 'Destinations could not be loaded.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, retry, search]);

  const setField = <K extends keyof DestinationDraft>(key: K, value: DestinationDraft[K]) => {
    setDraft((current) => ({ ...current, [key]: value }));
  };

  const edit = (destination: DestinationApiRecord) => {
    setEditing(destination);
    setDraft({
      name: destination.name,
      description: destination.description,
      flag_emoji: destination.flag_emoji,
      primary_language: destination.primary_language,
      average_tuition_fee: destination.average_tuition_fee,
      average_living_cost: destination.average_living_cost,
      work_while_studying: destination.work_while_studying ?? false,
      work_hours_per_week: String(destination.work_hours_per_week ?? 0),
      post_study_work_visa: destination.post_study_work_visa ?? false,
      post_study_work_duration: destination.post_study_work_duration ?? '',
      english_required: destination.english_required ?? true,
      official_education_website: destination.official_education_website ?? '',
      embassy_website: destination.embassy_website ?? '',
      is_popular: destination.is_popular,
      is_featured: destination.is_featured,
    });
    setFormError('');
  };

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setFormError('');
    setNotice('');
    const payload: Partial<DestinationApiRecord> = {
      name: draft.name,
      description: draft.description,
      flag_emoji: draft.flag_emoji,
      primary_language: draft.primary_language,
      average_tuition_fee: draft.average_tuition_fee,
      average_living_cost: draft.average_living_cost,
      work_while_studying: draft.work_while_studying,
      work_hours_per_week: Number(draft.work_hours_per_week),
      post_study_work_visa: draft.post_study_work_visa,
      post_study_work_duration: draft.post_study_work_duration,
      english_required: draft.english_required,
      official_education_website: draft.official_education_website,
      embassy_website: draft.embassy_website,
      is_popular: draft.is_popular,
      is_featured: draft.is_featured,
    };
    try {
      if (editing) {
        await api.admin.updateDestination(editing.slug, payload);
        setNotice('Destination updated.');
      } else {
        await api.admin.createDestination(payload);
        setNotice('Destination created.');
      }
      setEditing(null);
      setDraft(EMPTY_DRAFT);
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setFormError(getApiErrorMessage(requestError, 'Destination changes could not be saved.'));
    } finally {
      setSaving(false);
    }
  };

  const toggleArchive = async (destination: DestinationApiRecord) => {
    setLoading(true);
    setError('');
    setNotice('');
    try {
      if (destination.is_active === false) {
        await api.admin.restoreDestination(destination.slug);
        setNotice('Destination restored.');
      } else {
        await api.admin.archiveDestination(destination.slug);
        setNotice('Destination archived.');
      }
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setLoading(false);
      setError(getApiErrorMessage(requestError, 'Destination status could not be changed.'));
    }
  };

  return (
    <div className="space-y-5">
      <AdminPanel>
        <h3 className="text-lg font-semibold text-gray-900">Study destinations</h3>
        <label className="mb-4 mt-3 block text-sm font-medium text-gray-700">
          Search
          <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={search} onChange={(event) => { setLoading(true); setPage(1); setSearch(event.target.value); }} placeholder="Destination or language" />
        </label>
        {notice && <p className="mb-3 text-sm text-emerald-700" role="status">{notice}</p>}
        {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
        {loading ? <AdminLoading label="Loading destinations…" /> : error && !results ? (
          <AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} />
        ) : !results?.results.length ? <AdminEmpty label="No destinations found." /> : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[700px] text-left text-sm">
                <thead className="border-b border-gray-200 text-xs uppercase text-gray-500"><tr><th className="py-3 pr-4">Destination</th><th className="py-3 pr-4">Language / costs</th><th className="py-3 pr-4">Visibility</th><th className="py-3">Actions</th></tr></thead>
                <tbody className="divide-y divide-gray-100">
                  {results.results.map((destination) => (
                    <tr key={destination.id}>
                      <td className="py-4 pr-4"><p className="font-semibold text-gray-900">{destination.flag_emoji} {destination.name}</p><p className="text-gray-600">{destination.description}</p></td>
                      <td className="py-4 pr-4">{destination.primary_language}<br /><span className="text-gray-500">Tuition {destination.average_tuition_fee} · Living {destination.average_living_cost}</span></td>
                      <td className="py-4 pr-4">{destination.is_active === false ? 'Archived' : 'Active'}</td>
                      <td className="py-4"><div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" onClick={() => edit(destination)}>Edit</Button><Button size="sm" variant="outline" onClick={() => void toggleArchive(destination)}>{destination.is_active === false ? 'Restore' : 'Archive'}</Button></div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between"><Button variant="outline" disabled={!results.previous} onClick={() => { setLoading(true); setPage((value) => Math.max(1, value - 1)); }}>Previous</Button><span className="text-sm text-gray-600">Page {page} · {results.count} total</span><Button variant="outline" disabled={!results.next} onClick={() => { setLoading(true); setPage((value) => value + 1); }}>Next</Button></div>
          </>
        )}
      </AdminPanel>

      <AdminPanel>
        <h3 className="text-lg font-semibold text-gray-900">{editing ? 'Edit destination' : 'Add destination'}</h3>
        {formError && <p className="mb-3 text-sm text-red-700" role="alert">{formError}</p>}
        <form className="grid gap-4 md:grid-cols-2" onSubmit={(event) => void save(event)}>
          <label className="text-sm font-medium text-gray-700">Name<input required maxLength={100} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.name} onChange={(event) => setField('name', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Flag emoji<input maxLength={10} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.flag_emoji} onChange={(event) => setField('flag_emoji', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700 md:col-span-2">Description<textarea required rows={3} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.description} onChange={(event) => setField('description', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Primary language<input required className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.primary_language} onChange={(event) => setField('primary_language', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Average tuition fee<input type="number" min="0" step="0.01" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.average_tuition_fee} onChange={(event) => setField('average_tuition_fee', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Average monthly living cost<input type="number" min="0" step="0.01" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.average_living_cost} onChange={(event) => setField('average_living_cost', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Work hours per week<input type="number" min="0" max="40" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.work_hours_per_week} onChange={(event) => setField('work_hours_per_week', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Post-study work duration<input maxLength={100} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.post_study_work_duration} onChange={(event) => setField('post_study_work_duration', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Official education website<input type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.official_education_website} onChange={(event) => setField('official_education_website', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Embassy website<input type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.embassy_website} onChange={(event) => setField('embassy_website', event.target.value)} /></label>
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.work_while_studying} onChange={(event) => setField('work_while_studying', event.target.checked)} />Work allowed while studying</label>
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.post_study_work_visa} onChange={(event) => setField('post_study_work_visa', event.target.checked)} />Post-study work visa available</label>
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.english_required} onChange={(event) => setField('english_required', event.target.checked)} />English required</label>
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.is_popular} onChange={(event) => setField('is_popular', event.target.checked)} />Popular</label>
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.is_featured} onChange={(event) => setField('is_featured', event.target.checked)} />Featured</label>
          <div className="flex flex-wrap gap-3 md:col-span-2"><Button type="submit" isLoading={saving}>{editing ? 'Save destination' : 'Create destination'}</Button>{editing && <Button type="button" variant="outline" onClick={() => { setEditing(null); setDraft(EMPTY_DRAFT); }}>Cancel edit</Button>}</div>
        </form>
      </AdminPanel>
    </div>
  );
}
