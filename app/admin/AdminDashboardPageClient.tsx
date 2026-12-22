'use client';

import axios from 'axios';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Footer } from '@/components/layout/Footer';
import { Navigation } from '@/components/layout/Navigation';
import { useAuth } from '@/components/auth/AuthProvider';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { AdminOverviewApiRecord, api } from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import {
  ADMIN_SECTIONS,
  AdminManagementPanel,
  AdminSection,
} from './management/AdminManagementPanel';

const APPLICATION_STATUSES = [
  'DRAFT',
  'SUBMITTED',
  'UNDER_REVIEW',
  'ACCEPTED',
  'REJECTED',
  'WAITLISTED',
  'WITHDRAWN',
] as const;

const CONSULTATION_STATUSES = ['PENDING', 'CONFIRMED', 'COMPLETED', 'CANCELLED', 'NO_SHOW'] as const;

function formatLabel(value: string): string {
  return value.replaceAll('_', ' ').toLocaleLowerCase().replace(/(^|\s)\S/g, (letter) => letter.toLocaleUpperCase());
}

function MetricCard({ label, value, description }: { label: string; value: number; description: string }) {
  return (
    <Card as="article">
      <CardHeader>
        <CardDescription>{description}</CardDescription>
        <CardTitle className="mt-2 text-3xl">{value.toLocaleString()}</CardTitle>
      </CardHeader>
      <CardContent className="text-sm font-medium text-gray-700">{label}</CardContent>
    </Card>
  );
}

export default function AdminDashboardPage() {
  const router = useRouter();
  const {
    user,
    status: authStatus,
    error: authError,
    retry: retryAuth,
  } = useAuth();
  const [overview, setOverview] = useState<AdminOverviewApiRecord | null>(null);
  const [errorMessage, setErrorMessage] = useState('');
  const [serverForbidden, setServerForbidden] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [activeSection, setActiveSection] = useState<AdminSection>('overview');
  const isAdministrator = user?.role === 'ADMIN' || user?.role === 'SUPERADMIN';
  const loading = authStatus === 'loading'
    || (authStatus === 'authenticated' && isAdministrator && !overview && !errorMessage && !serverForbidden);
  const forbidden = authStatus === 'authenticated' && (!isAdministrator || serverForbidden);
  const visibleError = authStatus === 'error' ? authError : errorMessage;

  useEffect(() => {
    let active = true;
    if (authStatus === 'anonymous') {
      router.replace('/student/login');
      return () => {
        active = false;
      };
    }
    if (authStatus !== 'authenticated' || !user || !isAdministrator) return;

    api.admin.overview()
      .then((data) => {
        if (active) setOverview(data);
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (axios.isAxiosError(error) && error.response?.status === 403) {
          setServerForbidden(true);
          return;
        }
        setErrorMessage(getApiErrorMessage(error, 'The admin overview could not be loaded.'));
      })

    return () => {
      active = false;
    };
  }, [authStatus, isAdministrator, router, user]);

  const handleLogout = async () => {
    setLoggingOut(true);
    try {
      await api.auth.logout();
    } finally {
      router.replace('/student/login');
    }
  };

  const content = loading ? (
    <p className="py-16 text-center text-gray-600" role="status">Loading administrator overview…</p>
  ) : forbidden ? (
    <div className="py-16 text-center" role="alert">
      <h1 className="text-2xl font-bold text-gray-900">Administrator access required</h1>
      <p className="mt-2 text-gray-600">This overview is available only to administrator accounts.</p>
    </div>
  ) : visibleError ? (
    <div className="py-16 text-center" role="alert">
      <h1 className="text-2xl font-bold text-gray-900">Overview unavailable</h1>
      <p className="mt-2 text-gray-700">{visibleError}</p>
      <Button
        className="mt-5"
        onClick={() => {
          setErrorMessage('');
          setServerForbidden(false);
          retryAuth();
        }}
      >
        Try Again
      </Button>
    </div>
  ) : overview ? (
    <>
      <header className="mb-8 flex flex-wrap items-start justify-between gap-4 rounded-2xl bg-brand-navy p-6 text-white shadow-sm sm:p-8">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-brand-gold">Administrator workspace</p>
          <h1 className="mt-1 text-3xl font-bold">
            {activeSection === 'overview'
              ? 'Admin Overview'
              : ADMIN_SECTIONS.find((section) => section.id === activeSection)?.label}
          </h1>
          <p className="mt-2 text-gray-200">Live platform totals for {user?.full_name || user?.email}.</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Button variant="outline" className="border-white/50 text-white hover:bg-white/10" onClick={() => router.push('/notifications')}>Notifications</Button>
          <Button variant="outline" className="border-white/50 text-white hover:bg-white/10" isLoading={loggingOut} onClick={handleLogout}>Sign Out</Button>
        </div>
      </header>

      <nav className="mb-6 flex gap-2 overflow-x-auto rounded-xl border border-gray-200 bg-white p-2" aria-label="Admin dashboard sections">
        {ADMIN_SECTIONS
          .filter((section) => !section.superadminOnly || user?.role === 'SUPERADMIN')
          .map((section) => (
            <Button
              key={section.id}
              size="sm"
              variant={activeSection === section.id ? 'primary' : 'outline'}
              aria-current={activeSection === section.id ? 'page' : undefined}
              onClick={() => setActiveSection(section.id)}
            >
              {section.label}
            </Button>
          ))}
      </nav>

      {activeSection === 'overview' ? (
      <>
      <section aria-labelledby="accounts-heading" className="mb-8">
        <h2 id="accounts-heading" className="mb-4 text-xl font-semibold text-gray-900">Accounts</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <MetricCard label="Registered users" value={overview.users.registered ?? overview.users.students + overview.users.consultants + overview.users.administrators} description="All platform accounts" />
          <MetricCard label="Students" value={overview.users.students} description="Registered student accounts" />
          <MetricCard label="Consultants" value={overview.users.consultants} description="Consultant accounts" />
          <MetricCard label="Administrators" value={overview.users.administrators} description="Administrator accounts" />
          <MetricCard label="Verified students" value={overview.users.verified_students ?? 0} description="Email-verified students" />
        </div>
      </section>

      <section aria-labelledby="catalogues-heading" className="mb-8">
        <h2 id="catalogues-heading" className="mb-4 text-xl font-semibold text-gray-900">Published catalogues</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricCard label="Scholarships" value={overview.catalogues.published_scholarships} description="Published scholarship records" />
          <MetricCard label="Universities" value={overview.catalogues.universities} description="University records" />
          <MetricCard label="Destinations" value={overview.catalogues.destinations} description="Destination records" />
          <MetricCard label="Services" value={overview.catalogues.active_services} description="Active service listings" />
        </div>
      </section>

      <section aria-labelledby="opportunities-heading" className="mb-8">
        <h2 id="opportunities-heading" className="mb-4 text-xl font-semibold text-gray-900">Opportunity collection</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <MetricCard
            label="All opportunities"
            value={overview.opportunities.total ?? overview.opportunities.published}
            description="Published and review-queue listings"
          />
          <MetricCard
            label="Published opportunities"
            value={overview.opportunities.published}
            description="Verified and currently public listings"
          />
          <MetricCard
            label="Awaiting review"
            value={overview.opportunities.pending_review}
            description="Collected records linked to opportunities"
          />
          <MetricCard
            label="Active sources"
            value={overview.opportunities.active_sources}
            description="Official sources enabled for collection"
          />
        </div>
      </section>

      <section className="grid gap-6 lg:grid-cols-2" aria-label="Workflow totals">
        <Card as="section">
          <CardHeader>
            <CardTitle as="h2">Applications</CardTitle>
            <CardDescription>{overview.applications.total.toLocaleString()} total applications</CardDescription>
          </CardHeader>
          <CardContent>
            <dl className="divide-y divide-gray-100">
              {APPLICATION_STATUSES.map((status) => (
                <div key={status} className="flex justify-between gap-4 py-2">
                  <dt className="text-gray-700">{formatLabel(status)}</dt>
                  <dd className="font-semibold text-gray-900">{(overview.applications.by_status[status] ?? 0).toLocaleString()}</dd>
                </div>
              ))}
            </dl>
          </CardContent>
        </Card>
        <Card as="section">
          <CardHeader>
            <CardTitle as="h2">Consultations</CardTitle>
            <CardDescription>{overview.consultations.total.toLocaleString()} total consultations</CardDescription>
          </CardHeader>
          <CardContent>
            <dl className="divide-y divide-gray-100">
              {CONSULTATION_STATUSES.map((status) => (
                <div key={status} className="flex justify-between gap-4 py-2">
                  <dt className="text-gray-700">{formatLabel(status)}</dt>
                  <dd className="font-semibold text-gray-900">{(overview.consultations.by_status[status] ?? 0).toLocaleString()}</dd>
                </div>
              ))}
            </dl>
          </CardContent>
        </Card>
      </section>
      </>
      ) : (
        <AdminManagementPanel
          section={activeSection}
          isSuperadmin={user?.role === 'SUPERADMIN'}
        />
      )}
    </>
  ) : null;

  return (
    <div className="flex min-h-screen flex-col">
      <Navigation />
      <main id="main-content" tabIndex={-1} className="flex-1 bg-gray-50 px-4 py-12 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-6xl">{content}</div>
      </main>
      <Footer />
    </div>
  );
}
