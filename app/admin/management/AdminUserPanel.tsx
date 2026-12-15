'use client';

import { FormEvent, useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import { PaginatedResponse, UserApiRecord, api } from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import {
  AdminEmpty,
  AdminError,
  AdminLoading,
  AdminNotice,
  AdminPanel,
} from './AdminManagementPrimitives';

type UserDraft = {
  first_name: string;
  last_name: string;
  phone_number: string;
  role: UserApiRecord['role'];
  is_active: boolean;
};

function joinedDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(date);
}

export function AdminUserPanel({ isSuperadmin }: { isSuperadmin: boolean }) {
  const [results, setResults] = useState<PaginatedResponse<UserApiRecord> | null>(null);
  const [search, setSearch] = useState('');
  const [role, setRole] = useState('');
  const [activeFilter, setActiveFilter] = useState('');
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [editing, setEditing] = useState<UserApiRecord | null>(null);
  const [draft, setDraft] = useState<UserDraft | null>(null);

  useEffect(() => {
    let active = true;
    api.admin.users({
      page,
      search: search || undefined,
      role: role ? role as UserApiRecord['role'] : undefined,
      is_active: activeFilter ? activeFilter === 'active' : undefined,
    })
      .then((response) => {
        if (!active) return;
        setResults(response);
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Accounts could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activeFilter, page, retry, role, search]);

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!editing || !draft) return;
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const updated = await api.admin.updateUser(editing.id, {
        first_name: draft.first_name,
        last_name: draft.last_name,
        phone_number: draft.phone_number,
        is_active: draft.is_active,
        ...(isSuperadmin ? { role: draft.role } : {}),
      });
      setEditing(updated);
      setDraft({
        first_name: updated.first_name,
        last_name: updated.last_name,
        phone_number: updated.phone_number,
        role: updated.role,
        is_active: updated.is_active ?? true,
      });
      setNotice('Account updated.');
      setLoading(true);
      setRetry((value) => value + 1);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'Account changes could not be saved.'));
    } finally {
      setSaving(false);
    }
  };

  const beginEdit = (user: UserApiRecord) => {
    setEditing(user);
    setDraft({
      first_name: user.first_name,
      last_name: user.last_name,
      phone_number: user.phone_number,
      role: user.role,
      is_active: user.is_active ?? true,
    });
    setNotice('');
  };

  return (
    <AdminPanel>
      <div className="mb-5">
        <h2 className="text-xl font-semibold text-gray-900">Student and consultant accounts</h2>
        <p className="mt-1 text-sm text-gray-600">Email verification is read-only. Administrators may manage account details and active status; only superadmins may change roles.</p>
      </div>
      <div className="mb-4 grid gap-3 sm:grid-cols-3">
        <label className="text-sm font-medium text-gray-700">Search accounts<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={search} onChange={(event) => { setLoading(true); setPage(1); setSearch(event.target.value); }} placeholder="Name, email, phone" /></label>
        <label className="text-sm font-medium text-gray-700">Role<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={role} onChange={(event) => { setLoading(true); setPage(1); setRole(event.target.value); }}><option value="">Students and consultants</option><option value="STUDENT">Students</option><option value="CONSULTANT">Consultants</option>{isSuperadmin && <><option value="ADMIN">Administrators</option><option value="SUPERADMIN">Superadmins</option></>}</select></label>
        <label className="text-sm font-medium text-gray-700">Account status<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={activeFilter} onChange={(event) => { setLoading(true); setPage(1); setActiveFilter(event.target.value); }}><option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></select></label>
      </div>
      {notice && <AdminNotice>{notice}</AdminNotice>}
      {error && <p className="mb-3 text-sm text-red-700" role="alert">{error}</p>}
      {loading ? <AdminLoading label="Loading accounts…" /> : error && !results ? <AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} /> : !results?.results.length ? <AdminEmpty label="No accounts match this search." /> : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px] text-left text-sm">
              <thead className="border-b border-gray-200 text-xs uppercase text-gray-500"><tr><th className="py-3 pr-4">Account</th><th className="py-3 pr-4">Role / verification</th><th className="py-3 pr-4">Status</th><th className="py-3 pr-4">Joined</th><th className="py-3">Management</th></tr></thead>
              <tbody className="divide-y divide-gray-100">
                {results.results.map((user) => (
                  <tr key={user.id} className="align-top">
                    <td className="py-4 pr-4"><p className="font-semibold text-gray-900">{user.full_name || `${user.first_name} ${user.last_name}`}</p><p className="text-gray-600">{user.email}</p><p className="text-xs text-gray-500">{user.phone_number || 'No phone number'}</p></td>
                    <td className="py-4 pr-4">
                      {user.role}
                      <p className={user.is_verified ? 'text-emerald-700' : 'text-amber-700'}>
                        Email {user.is_verified ? 'verified' : 'not verified'}
                      </p>
                      <p className={user.phone_verified ? 'text-emerald-700' : 'text-amber-700'}>
                        Phone {user.phone_verified ? 'verified' : 'not verified'}
                      </p>
                      {user.role === 'CONSULTANT' && <p className="text-xs text-gray-500">Professional verification: {(user.consultant_verification_status ?? 'PENDING').replaceAll('_', ' ')}</p>}
                    </td>
                    <td className="py-4 pr-4">{user.is_active === false ? 'Inactive' : 'Active'}</td>
                    <td className="py-4 pr-4 whitespace-nowrap">{joinedDate(user.date_joined)}</td>
                    <td className="py-4"><Button size="sm" variant="outline" onClick={() => beginEdit(user)}>Edit account</Button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-4 flex items-center justify-between">
            <Button variant="outline" disabled={!results.previous} onClick={() => { setLoading(true); setPage((value) => Math.max(1, value - 1)); }}>Previous</Button>
            <span className="text-sm text-gray-600">Page {page} · {results.count} accounts</span>
            <Button variant="outline" disabled={!results.next} onClick={() => { setLoading(true); setPage((value) => value + 1); }}>Next</Button>
          </div>
        </>
      )}
      {editing && draft && (
        <form className="mt-6 grid gap-4 rounded-xl border border-gray-200 bg-gray-50 p-4 md:grid-cols-2" onSubmit={(event) => void save(event)}>
          <div className="md:col-span-2"><h3 className="font-semibold text-gray-900">Manage {editing.email}</h3><p className="text-sm text-gray-600">Account ID: {editing.id} · Email: {editing.is_verified ? 'verified' : 'not verified'} · Phone: {editing.phone_verified ? 'verified' : 'not verified'}{editing.role === 'CONSULTANT' ? ` · Professional verification: ${(editing.consultant_verification_status ?? 'PENDING').replaceAll('_', ' ')}` : ''}. Verification is read-only here.</p></div>
          <label className="text-sm font-medium text-gray-700">First name<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.first_name} onChange={(event) => setDraft({ ...draft, first_name: event.target.value })} /></label>
          <label className="text-sm font-medium text-gray-700">Last name<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.last_name} onChange={(event) => setDraft({ ...draft, last_name: event.target.value })} /></label>
          <label className="text-sm font-medium text-gray-700">Phone number<input className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.phone_number} onChange={(event) => setDraft({ ...draft, phone_number: event.target.value })} /></label>
          {isSuperadmin && <label className="text-sm font-medium text-gray-700">Role<select className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2" value={draft.role} onChange={(event) => setDraft({ ...draft, role: event.target.value as UserDraft['role'] })}>{(['STUDENT', 'CONSULTANT', 'ADMIN', 'SUPERADMIN'] as const).map((value) => <option key={value} value={value}>{value}</option>)}</select></label>}
          <label className="flex items-center gap-2 text-sm font-medium text-gray-700"><input type="checkbox" checked={draft.is_active} onChange={(event) => setDraft({ ...draft, is_active: event.target.checked })} />Account active</label>
          <div className="flex gap-3 md:col-span-2"><Button type="submit" isLoading={saving}>Save account</Button><Button type="button" variant="outline" onClick={() => { setEditing(null); setDraft(null); }}>Close</Button></div>
        </form>
      )}
    </AdminPanel>
  );
}
