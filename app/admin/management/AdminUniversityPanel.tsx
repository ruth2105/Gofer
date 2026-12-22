'use client';

import { FormEvent, useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import {
  PaginatedResponse,
  UniversityApiRecord,
  api,
} from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import {
  AdminEmpty,
  AdminError,
  AdminLoading,
  AdminPanel,
} from './AdminManagementPrimitives';

type UniversityDraft = {
  name: string;
  description: string;
  country: string;
  city: string;
  type: string;
  address: string;
  website_url: string;
  admissions_email: string;
  phone_number: string;
  is_featured: boolean;
  is_partner: boolean;
};

const EMPTY_DRAFT: UniversityDraft = {
  name: '',
  description: '',
  country: '',
  city: '',
  type: 'PUBLIC',
  address: '',
  website_url: '',
  admissions_email: '',
  phone_number: '',
  is_featured: false,
  is_partner: false,
};

export function AdminUniversityPanel() {
  const [results, setResults] = useState<PaginatedResponse<UniversityApiRecord> | null>(null);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState<UniversityApiRecord | null>(null);
  const [draft, setDraft] = useState<UniversityDraft>(EMPTY_DRAFT);
  const [error, setError] = useState('');
  const [formError, setFormError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    api.admin.universities({ page, search: search || undefined })
      .then((response) => {
        if (!active) return;
        setResults(response);
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) setError(getApiErrorMessage(requestError, 'Universities could not be loaded.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, retry, search]);

  const setField = <K extends keyof UniversityDraft>(key: K, value: UniversityDraft[K]) => {
    setDraft((current) => ({ ...current, [key]: value }));
  };

  const edit = (university: UniversityApiRecord) => {
    setEditing(university);
    setDraft({
      name: university.name,
      description: university.description ?? '',
      country: university.country,
      city: university.city,
      type: university.type,
      address: university.address ?? '',
      website_url: university.website_url ?? '',
      admissions_email: university.admissions_email ?? '',
      phone_number: university.phone_number ?? '',
      is_featured: university.is_featured,
      is_partner: university.is_partner,
    });
    setFormError('');
  };

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setFormError('');
    setNotice('');
    const payload: Partial<UniversityApiRecord> = { ...draft };
    try {
      if (editing) {
        await api.admin.updateUniversity(editing.slug, payload);
        setNotice('University updated.');
      } else {
        await api.admin.createUniversity(payload);
        setNotice('University created.');
      }
      setEditing(null);
      setDraft(EMPTY_DRAFT);
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setFormError(getApiErrorMessage(requestError, 'University changes could not be saved.'));
    } finally {
      setSaving(false);
    }
  };

  const toggleArchive = async (university: UniversityApiRecord) => {
    setLoading(true);
    setError('');
    setNotice('');
    try {
      if (university.is_active === false) {
        await api.admin.restoreUniversity(university.slug);
        setNotice('University restored.');
      } else {
        await api.admin.archiveUniversity(university.slug);
        setNotice('University archived.');
      }
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setLoading(false);
      setError(getApiErrorMessage(requestError, 'University status could not be changed.'));
    }
  };

  return (
    <div className="space-y-5">
      <AdminPanel>
        <h3 className="text-lg font-semibold text-gray-900">University catalogue</h3>
        <label className="mb-4 mt-3 block text-sm font-medium text-gray-700">
          Search
          <input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={search} onChange={(event) => { setLoading(true); setPage(1); setSearch(event.target.value); }} placeholder="University, country, or city" />
        </label>
        {notice && <p className="mb-3 text-sm text-emerald-700" role="status">{notice}</p>}
        {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
        {loading ? <AdminLoading label="Loading universities…" /> : error && !results ? (
          <AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} />
        ) : !results?.results.length ? <AdminEmpty label="No universities found." /> : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[700px] text-left text-sm">
                <thead className="border-b border-gray-200 text-xs uppercase text-gray-500"><tr><th className="py-3 pr-4">University</th><th className="py-3 pr-4">Location / type</th><th className="py-3 pr-4">Visibility</th><th className="py-3">Actions</th></tr></thead>
                <tbody className="divide-y divide-gray-100">
                  {results.results.map((university) => (
                    <tr key={university.id}>
                      <td className="py-4 pr-4"><p className="font-semibold text-gray-900">{university.name}</p><p className="text-gray-600">{university.website_url}</p></td>
                      <td className="py-4 pr-4">{university.city}, {university.country}<br /><span className="text-gray-500">{university.type}</span></td>
                      <td className="py-4 pr-4">{university.is_active === false ? 'Archived' : 'Active'}</td>
                      <td className="py-4"><div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" onClick={() => edit(university)}>Edit</Button><Button size="sm" variant="outline" onClick={() => void toggleArchive(university)}>{university.is_active === false ? 'Restore' : 'Archive'}</Button></div></td>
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
        <h3 className="text-lg font-semibold text-gray-900">{editing ? 'Edit university' : 'Add university'}</h3>
        {formError && <p className="mb-3 text-sm text-red-700" role="alert">{formError}</p>}
        <form className="grid gap-4 md:grid-cols-2" onSubmit={(event) => void save(event)}>
          <label className="text-sm font-medium text-gray-700">Name<input required maxLength={300} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.name} onChange={(event) => setField('name', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Type<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.type} onChange={(event) => setField('type', event.target.value)}>{['PUBLIC', 'PRIVATE', 'RESEARCH', 'LIBERAL_ARTS', 'TECHNICAL'].map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Country<input required className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.country} onChange={(event) => setField('country', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">City<input required className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.city} onChange={(event) => setField('city', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700 md:col-span-2">Description<textarea required rows={3} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.description} onChange={(event) => setField('description', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Website<input required type="url" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.website_url} onChange={(event) => setField('website_url', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Address<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.address} onChange={(event) => setField('address', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Admissions email<input type="email" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.admissions_email} onChange={(event) => setField('admissions_email', event.target.value)} /></label>
          <label className="text-sm font-medium text-gray-700">Phone<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.phone_number} onChange={(event) => setField('phone_number', event.target.value)} /></label>
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.is_featured} onChange={(event) => setField('is_featured', event.target.checked)} />Featured</label>
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.is_partner} onChange={(event) => setField('is_partner', event.target.checked)} />Partner university</label>
          <div className="flex flex-wrap gap-3 md:col-span-2"><Button type="submit" isLoading={saving}>{editing ? 'Save university' : 'Create university'}</Button>{editing && <Button type="button" variant="outline" onClick={() => { setEditing(null); setDraft(EMPTY_DRAFT); }}>Cancel edit</Button>}</div>
        </form>
      </AdminPanel>
    </div>
  );
}
