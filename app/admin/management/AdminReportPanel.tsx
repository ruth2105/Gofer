'use client';

import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/Button';
import { AdminReportApiRecord, api } from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import {
  AdminEmpty,
  AdminError,
  AdminLoading,
  AdminPanel,
} from './AdminManagementPrimitives';

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-4">
      <dt className="text-sm text-gray-600">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold text-brand-navy">{value.toLocaleString()}</dd>
    </div>
  );
}

function statusRows(statuses: Record<string, number>) {
  return Object.entries(statuses).sort(([a], [b]) => a.localeCompare(b));
}

export function AdminReportPanel() {
  const [report, setReport] = useState<AdminReportApiRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let active = true;
    api.admin.reports()
      .then((response) => {
        if (!active) return;
        setReport(response);
        setError('');
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(getApiErrorMessage(requestError, 'Administrative reports could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [retry]);

  const exportCsv = async () => {
    setExporting(true);
    setError('');
    try {
      const file = await api.admin.exportReport();
      const url = URL.createObjectURL(file);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'gofer-admin-report.csv';
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (requestError: unknown) {
      setError(getApiErrorMessage(requestError, 'CSV export could not be downloaded.'));
    } finally {
      setExporting(false);
    }
  };

  if (loading) return <AdminPanel><AdminLoading label="Loading reports…" /></AdminPanel>;
  if (error && !report) return <AdminPanel><AdminError message={error} onRetry={() => { setLoading(true); setRetry((value) => value + 1); }} /></AdminPanel>;
  if (!report) return <AdminPanel><AdminEmpty label="No report data is available." /></AdminPanel>;

  const applicationStatuses = statusRows(report.applications.by_status);
  const savedStatuses = statusRows(report.saved_opportunities?.by_status ?? {});
  const consultationStatuses = statusRows(report.consultations.by_status);
  const collectionStatuses = statusRows(report.collections?.by_status ?? {});

  return (
    <div className="space-y-5">
      <AdminPanel>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div><h2 className="text-xl font-semibold text-gray-900">Reports and analytics</h2><p className="mt-1 text-sm text-gray-600">Live aggregate counts from the existing accounts, opportunity, application, saved-listing, and collection tables.</p><p className="mt-1 text-xs text-gray-500">As of {new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(report.as_of))}</p></div>
          <Button isLoading={exporting} onClick={() => void exportCsv()}>Export CSV</Button>
        </div>
        {error && <p className="mt-3 text-sm text-red-700" role="alert">{error}</p>}
      </AdminPanel>

      <AdminPanel>
        <h3 className="mb-4 text-lg font-semibold text-gray-900">Registered accounts</h3>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Metric label="All registered users" value={report.users.registered ?? 0} />
          <Metric label="Students" value={report.users.students} />
          <Metric label="Consultants" value={report.users.consultants} />
          <Metric label="Active students" value={report.users.active_students ?? 0} />
          <Metric label="Active consultants" value={report.users.active_consultants ?? 0} />
          <Metric label="Verified students" value={report.users.verified_students ?? 0} />
        </div>
      </AdminPanel>

      <AdminPanel>
        <h3 className="mb-4 text-lg font-semibold text-gray-900">Opportunity and source health</h3>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Metric label="All opportunities" value={report.opportunities.total ?? 0} />
          <Metric label="Public opportunities" value={report.opportunities.published} />
          <Metric label="Awaiting review" value={report.opportunities.pending_review} />
          <Metric label="Enabled official sources" value={report.opportunities.active_sources} />
        </div>
        <div className="mt-5 grid gap-5 lg:grid-cols-2">
          <section><h4 className="mb-2 font-semibold text-gray-900">Opportunity categories</h4>{report.opportunities.categories?.length ? <ul className="divide-y divide-gray-100">{report.opportunities.categories.map((row) => <li key={row.category} className="flex justify-between py-2 text-sm"><span>{row.category.replaceAll('_', ' ')}</span><strong>{row.count}</strong></li>)}</ul> : <p className="text-sm text-gray-600">No opportunities recorded.</p>}</section>
          <section><h4 className="mb-2 font-semibold text-gray-900">Official sources</h4>{report.opportunities.sources?.length ? <ul className="divide-y divide-gray-100">{report.opportunities.sources.map((row) => <li key={row.id} className="flex flex-wrap justify-between gap-2 py-2 text-sm"><span>{row.name} · {row.reliability_status}{row.is_active ? '' : ' · disabled'}</span><span>{row.record_count} records / {row.verified_record_count} verified / {row.run_count} runs</span></li>)}</ul> : <p className="text-sm text-gray-600">No sources registered.</p>}</section>
        </div>
      </AdminPanel>

      <div className="grid gap-5 lg:grid-cols-2">
        <AdminPanel>
          <h3 className="mb-3 text-lg font-semibold text-gray-900">Applications</h3>
          <p className="mb-2 text-sm text-gray-600">{report.applications.total.toLocaleString()} total</p>
          {applicationStatuses.length ? <ul className="divide-y divide-gray-100">{applicationStatuses.map(([label, count]) => <li key={label} className="flex justify-between py-2 text-sm"><span>{label.replaceAll('_', ' ')}</span><strong>{count}</strong></li>)}</ul> : <p className="text-sm text-gray-600">No application records.</p>}
        </AdminPanel>
        <AdminPanel>
          <h3 className="mb-3 text-lg font-semibold text-gray-900">Saved opportunities</h3>
          <p className="mb-2 text-sm text-gray-600">{(report.saved_opportunities?.total ?? 0).toLocaleString()} total saves</p>
          {savedStatuses.length ? <ul className="divide-y divide-gray-100">{savedStatuses.map(([label, count]) => <li key={label} className="flex justify-between py-2 text-sm"><span>{label.replaceAll('_', ' ')}</span><strong>{count}</strong></li>)}</ul> : <p className="text-sm text-gray-600">No saved opportunities.</p>}
        </AdminPanel>
        <AdminPanel>
          <h3 className="mb-3 text-lg font-semibold text-gray-900">Consultations</h3>
          <p className="mb-2 text-sm text-gray-600">{report.consultations.total.toLocaleString()} total requests</p>
          {consultationStatuses.length ? <ul className="divide-y divide-gray-100">{consultationStatuses.map(([label, count]) => <li key={label} className="flex justify-between py-2 text-sm"><span>{label.replaceAll('_', ' ')}</span><strong>{count}</strong></li>)}</ul> : <p className="text-sm text-gray-600">No consultation records.</p>}
        </AdminPanel>
        <AdminPanel>
          <h3 className="mb-3 text-lg font-semibold text-gray-900">Collection statistics</h3>
          <p className="mb-2 text-sm text-gray-600">{report.collections?.total ?? 0} total runs · {report.collections?.success_rate ?? 0}% successful completed runs</p>
          {collectionStatuses.length ? <ul className="divide-y divide-gray-100">{collectionStatuses.map(([label, count]) => <li key={label} className="flex justify-between py-2 text-sm"><span>{label.replaceAll('_', ' ')}</span><strong>{count}</strong></li>)}</ul> : <p className="text-sm text-gray-600">No collection runs.</p>}
        </AdminPanel>
      </div>
    </div>
  );
}
