'use client';

import { FormEvent, useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import { AdminServiceApiRecord, PaginatedResponse, UserApiRecord, api } from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import {
  AdminEmpty,
  AdminError,
  AdminLoading,
  AdminNotice,
  AdminPanel,
} from './AdminManagementPrimitives';

type ServiceDraft = {
  title: string;
  short_description: string;
  description: string;
  category: string;
  price: string;
  currency: string;
  duration: string;
  features: string;
  consultant: string;
  is_active: boolean;
  is_featured: boolean;
};

const EMPTY_SERVICE: ServiceDraft = {
  title: '',
  short_description: '',
  description: '',
  category: 'CONSULTATION',
  price: '0',
  currency: 'USD',
  duration: '',
  features: '',
  consultant: '',
  is_active: true,
  is_featured: false,
};

const SERVICE_CATEGORIES = [
  'CONSULTATION', 'APPLICATION', 'DOCUMENT', 'VISA',
  'SCHOLARSHIP', 'ESSAY', 'INTERVIEW', 'OTHER',
];

export function AdminServicePanel() {
  const [results, setResults] = useState<PaginatedResponse<AdminServiceApiRecord> | null>(null);
  const [consultants, setConsultants] = useState<UserApiRecord[]>([]);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [editing, setEditing] = useState<AdminServiceApiRecord | null>(null);
  const [draft, setDraft] = useState<ServiceDraft>(EMPTY_SERVICE);
  const [error, setError] = useState('');
  const [formError, setFormError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    Promise.all([
      api.admin.services({ page, search: search || undefined }),
      api.admin.users({ page: 1, role: 'CONSULTANT' }),
    ])
      .then(([serviceResult, userResult]) => {
        if (!active) return;
        setResults(serviceResult);
        setConsultants(userResult.results);
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Services could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, retry, search]);

  const edit = (service: AdminServiceApiRecord) => {
    setEditing(service);
    setDraft({
      title: service.title,
      short_description: service.short_description,
      description: service.description,
      category: service.category,
      price: service.price,
      currency: service.currency,
      duration: service.duration,
      features: service.features.join('\n'),
      consultant: service.consultant ?? '',
      is_active: service.is_active,
      is_featured: service.is_featured,
    });
    setFormError('');
  };

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setLoading(true);
    setFormError('');
    setNotice('');
    const payload: Partial<AdminServiceApiRecord> = {
      title: draft.title,
      short_description: draft.short_description,
      description: draft.description,
      category: draft.category,
      price: draft.price,
      currency: draft.currency.toUpperCase(),
      duration: draft.duration,
      features: draft.features.split('\n').map((feature) => feature.trim()).filter(Boolean),
      consultant: draft.consultant || null,
      is_active: draft.is_active,
      is_featured: draft.is_featured,
    };
    try {
      if (editing) {
        await api.admin.updateService(editing.id, payload);
        setNotice('Service updated.');
      } else {
        await api.admin.createService(payload);
        setNotice('Service created.');
      }
      setEditing(null);
      setDraft(EMPTY_SERVICE);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setFormError(getApiErrorMessage(requestError, 'Service changes could not be saved.'));
    } finally {
      setSaving(false);
    }
  };

  const toggle = async (service: AdminServiceApiRecord, field: 'is_active' | 'is_featured') => {
    setError('');
    setNotice('');
    try {
      await api.admin.updateService(service.id, { [field]: !service[field] });
      setNotice(field === 'is_active' ? 'Service status updated.' : 'Featured status updated.');
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Service status could not be updated.'));
    }
  };

  return (
    <div className="space-y-5">
      <AdminPanel>
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div><h2 className="text-xl font-semibold text-gray-900">Services</h2><p className="mt-1 text-sm text-gray-600">Manage the live public service catalogue and active consultant assignments.</p></div>
          <Button onClick={() => { setEditing(null); setDraft(EMPTY_SERVICE); setFormError(''); }}>Add service</Button>
        </div>
        <label className="mb-4 block max-w-md text-sm font-medium text-gray-700">Search services<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={search} onChange={(event) => { setLoading(true); setPage(1); setSearch(event.target.value); }} placeholder="Title or description" /></label>
        {notice && <AdminNotice>{notice}</AdminNotice>}
        {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
        {loading ? <AdminLoading label="Loading services…" /> : error && !results ? <AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} /> : !results?.results.length ? <AdminEmpty label="No services are registered." /> : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[800px] text-left text-sm">
                <thead className="border-b border-gray-200 text-xs uppercase text-gray-500"><tr><th className="py-3 pr-4">Service</th><th className="py-3 pr-4">Price / provider</th><th className="py-3 pr-4">Catalogue status</th><th className="py-3">Actions</th></tr></thead>
                <tbody className="divide-y divide-gray-100">
                  {results.results.map((service) => {
                    const consultant = consultants.find((user) => user.id === service.consultant);
                    return (
                      <tr key={service.id}>
                        <td className="py-4 pr-4"><p className="font-semibold text-gray-900">{service.title}</p><p className="text-gray-600">{service.category} · {service.duration || 'Duration not specified'}</p><p className="text-xs text-gray-500">{service.short_description}</p></td>
                        <td className="py-4 pr-4">{service.price} {service.currency}<br /><span className="text-gray-500">{consultant?.full_name || (service.consultant ? consultant?.email : 'Platform service')}</span></td>
                        <td className="py-4 pr-4">{service.is_active ? 'Active' : 'Inactive'} · {service.is_featured ? 'Featured' : 'Standard'}<br /><span className="text-xs text-gray-500">{service.view_count} views · {service.purchase_count} purchases</span></td>
                        <td className="py-4"><div className="flex flex-wrap gap-2"><Button size="sm" variant="outline" onClick={() => edit(service)}>Edit</Button><Button size="sm" variant="outline" onClick={() => void toggle(service, 'is_active')}>{service.is_active ? 'Deactivate' : 'Activate'}</Button><Button size="sm" variant="outline" onClick={() => void toggle(service, 'is_featured')}>{service.is_featured ? 'Unfeature' : 'Feature'}</Button></div></td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between"><Button variant="outline" disabled={!results.previous} onClick={() => { setLoading(true); setPage((value) => Math.max(1, value - 1)); }}>Previous</Button><span className="text-sm text-gray-600">Page {page} · {results.count} services</span><Button variant="outline" disabled={!results.next} onClick={() => { setLoading(true); setPage((value) => value + 1); }}>Next</Button></div>
          </>
        )}
      </AdminPanel>

      <AdminPanel>
        <h3 className="text-lg font-semibold text-gray-900">{editing ? 'Edit service' : 'Create service'}</h3>
        {formError && <p className="my-3 text-sm text-red-700" role="alert">{formError}</p>}
        <form className="mt-4 grid gap-4 md:grid-cols-2" onSubmit={(event) => void save(event)}>
          <label className="text-sm font-medium text-gray-700">Title<input required maxLength={300} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.title} onChange={(event) => setDraft({ ...draft, title: event.target.value })} /></label>
          <label className="text-sm font-medium text-gray-700">Category<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.category} onChange={(event) => setDraft({ ...draft, category: event.target.value })}>{SERVICE_CATEGORIES.map((value) => <option key={value} value={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
          <label className="text-sm font-medium text-gray-700">Short description<input maxLength={500} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.short_description} onChange={(event) => setDraft({ ...draft, short_description: event.target.value })} /></label>
          <label className="text-sm font-medium text-gray-700">Duration<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.duration} onChange={(event) => setDraft({ ...draft, duration: event.target.value })} /></label>
          <label className="text-sm font-medium text-gray-700">Price<input required type="number" min="0" step="0.01" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.price} onChange={(event) => setDraft({ ...draft, price: event.target.value })} /></label>
          <label className="text-sm font-medium text-gray-700">Currency<input required maxLength={3} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.currency} onChange={(event) => setDraft({ ...draft, currency: event.target.value.toUpperCase() })} /></label>
          <label className="text-sm font-medium text-gray-700">Consultant (optional)<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.consultant} onChange={(event) => setDraft({ ...draft, consultant: event.target.value })}><option value="">Platform service</option>{consultants.map((user) => <option key={user.id} value={user.id} disabled={user.is_active === false && user.id !== editing?.consultant}>{user.full_name || user.email} · {user.email}{user.is_active === false ? ' (inactive)' : ''}</option>)}</select></label>
          <div className="flex flex-wrap items-center gap-5"><label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.is_active} onChange={(event) => setDraft({ ...draft, is_active: event.target.checked })} />Active</label><label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.is_featured} onChange={(event) => setDraft({ ...draft, is_featured: event.target.checked })} />Featured</label></div>
          <label className="text-sm font-medium text-gray-700 md:col-span-2">Description<textarea required rows={4} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.description} onChange={(event) => setDraft({ ...draft, description: event.target.value })} /></label>
          <label className="text-sm font-medium text-gray-700 md:col-span-2">Features / deliverables (one per line)<textarea rows={3} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.features} onChange={(event) => setDraft({ ...draft, features: event.target.value })} /></label>
          <div className="flex gap-3 md:col-span-2"><Button type="submit" isLoading={saving}>{editing ? 'Save service' : 'Create service'}</Button>{editing && <Button type="button" variant="outline" onClick={() => { setEditing(null); setDraft(EMPTY_SERVICE); }}>Cancel edit</Button>}</div>
        </form>
      </AdminPanel>
    </div>
  );
}
