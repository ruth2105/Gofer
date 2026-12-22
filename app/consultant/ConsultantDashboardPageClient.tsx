'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Footer } from '@/components/layout/Footer';
import { Navigation } from '@/components/layout/Navigation';
import { useAuth } from '@/components/auth/AuthProvider';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import {
  api,
  ConsultantApplicationApiRecord,
  DocumentListApiRecord,
  PaginatedResponse,
} from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';

const APPLICATION_STATUSES: ConsultantApplicationApiRecord['status'][] = [
  'DRAFT',
  'SUBMITTED',
  'UNDER_REVIEW',
  'ACCEPTED',
  'REJECTED',
  'WAITLISTED',
  'WITHDRAWN',
];

function formatStatus(status: ConsultantApplicationApiRecord['status']): string {
  return status.replaceAll('_', ' ').toLocaleLowerCase().replace(/(^|\s)\S/g, (letter) => letter.toLocaleUpperCase());
}

function formatDate(value: string | null): string {
  if (!value) return 'Not set';
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? 'Not set'
    : new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(date);
}

export default function ConsultantDashboardPage() {
  const router = useRouter();
  const {
    user,
    status: authStatus,
    error: authErrorMessage,
    retry: retryAuth,
  } = useAuth();
  const authLoading = authStatus === 'loading';
  const authError = authStatus === 'error';
  const forbidden = authStatus === 'authenticated' && user?.role !== 'CONSULTANT';
  const [applications, setApplications] = useState<PaginatedResponse<ConsultantApplicationApiRecord> | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<ConsultantApplicationApiRecord['status'] | ''>('');
  const [page, setPage] = useState(1);
  const [loggingOut, setLoggingOut] = useState(false);
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({});
  const [reviewErrors, setReviewErrors] = useState<Record<string, string>>({});
  const [updatingReviewId, setUpdatingReviewId] = useState('');
  const [expandedDocumentsId, setExpandedDocumentsId] = useState('');
  const [documentsByApplication, setDocumentsByApplication] = useState<
    Record<string, DocumentListApiRecord[]>
  >({});
  const [loadingDocumentsId, setLoadingDocumentsId] = useState('');
  const [documentErrors, setDocumentErrors] = useState<Record<string, string>>({});
  const [documentDownloadErrors, setDocumentDownloadErrors] = useState<Record<string, string>>({});
  const [downloadingDocumentId, setDownloadingDocumentId] = useState('');

  useEffect(() => {
    if (authStatus === 'anonymous') router.replace('/student/login');
  }, [authStatus, router]);

  useEffect(() => {
    if (!user || user.role !== 'CONSULTANT') return;
    let active = true;

    api.consultant.assignedApplications({
      page,
      search: search || undefined,
      status: status || undefined,
    })
      .then((result) => {
        if (active) setApplications(result);
      })
      .catch((error: unknown) => {
        if (active) {
          setErrorMessage(getApiErrorMessage(error, 'Assigned applications could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [page, reloadKey, search, status, user]);

  const handleSearch = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPage(1);
    setSearch(searchInput.trim());
    setLoading(true);
    setErrorMessage('');
    setReloadKey((key) => key + 1);
  };

  const handleLogout = async () => {
    setLoggingOut(true);
    try {
      await api.auth.logout();
    } finally {
      router.replace('/student/login');
    }
  };

  const handleStartReview = async (applicationId: string) => {
    setUpdatingReviewId(applicationId);
    setReviewErrors((current) => ({ ...current, [applicationId]: '' }));
    try {
      const updatedApplication = await api.consultant.startApplicationReview(
        applicationId,
        reviewNotes[applicationId] ?? ''
      );
      setApplications((current) => current && ({
        ...current,
        results: current.results.map((application) =>
          application.id === applicationId ? updatedApplication : application
        ),
      }));
      setReviewNotes((current) => ({ ...current, [applicationId]: '' }));
    } catch (error: unknown) {
      setReviewErrors((current) => ({
        ...current,
        [applicationId]: getApiErrorMessage(error, 'The application could not be moved into review.'),
      }));
    } finally {
      setUpdatingReviewId('');
    }
  };

  const loadApplicationDocuments = async (applicationId: string) => {
    setLoadingDocumentsId(applicationId);
    setDocumentErrors((current) => ({ ...current, [applicationId]: '' }));
    try {
      const documents = await api.documents.byApplication(applicationId);
      setDocumentsByApplication((current) => ({
        ...current,
        [applicationId]: documents,
      }));
    } catch (error: unknown) {
      setDocumentErrors((current) => ({
        ...current,
        [applicationId]: getApiErrorMessage(error, 'Application documents could not be loaded.'),
      }));
    } finally {
      setLoadingDocumentsId('');
    }
  };

  const toggleApplicationDocuments = (applicationId: string) => {
    if (expandedDocumentsId === applicationId) {
      setExpandedDocumentsId('');
      return;
    }

    setExpandedDocumentsId(applicationId);
    if (!Object.prototype.hasOwnProperty.call(documentsByApplication, applicationId)) {
      void loadApplicationDocuments(applicationId);
    }
  };

  const handleDocumentDownload = async (documentRecord: DocumentListApiRecord) => {
    setDownloadingDocumentId(documentRecord.id);
    setDocumentDownloadErrors((current) => ({ ...current, [documentRecord.id]: '' }));
    try {
      const file = await api.documents.download(documentRecord.id);
      const objectUrl = window.URL.createObjectURL(file);
      const link = window.document.createElement('a');
      const extension = documentRecord.file_extension.replace(/^\./, '') || 'bin';
      const safeTitle = documentRecord.title.replace(/[\\/:*?"<>|]/g, '_');
      link.href = objectUrl;
      link.download = safeTitle.toLowerCase().endsWith(`.${extension.toLowerCase()}`)
        ? safeTitle
        : `${safeTitle}.${extension}`;
      window.document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(objectUrl);
    } catch (error: unknown) {
      setDocumentDownloadErrors((current) => ({
        ...current,
        [documentRecord.id]: getApiErrorMessage(error, 'The document could not be downloaded.'),
      }));
    } finally {
      setDownloadingDocumentId('');
    }
  };

  const content = authLoading ? (
    <p className="py-16 text-center text-gray-600" role="status">Checking your session…</p>
  ) : authError ? (
    <div className="py-16 text-center" role="alert">
      <h1 className="text-2xl font-bold text-gray-900">Your account could not be loaded</h1>
      <p className="mt-2 text-gray-600">{authErrorMessage}</p>
      <Button
        className="mt-5"
        onClick={retryAuth}
      >
        Try Again
      </Button>
    </div>
  ) : forbidden ? (
    <div className="py-16 text-center" role="alert">
      <h1 className="text-2xl font-bold text-gray-900">Consultant access required</h1>
      <p className="mt-2 text-gray-600">This workspace is available only to consultant accounts.</p>
    </div>
  ) : (
    <>
      <header className="mb-8 flex flex-wrap items-start justify-between gap-4 rounded-2xl bg-brand-navy p-6 text-white shadow-sm sm:p-8">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-brand-gold">Consultant workspace</p>
          <h1 className="mt-1 text-3xl font-bold">Assigned applications</h1>
          <p className="mt-2 text-gray-200">Private work queue for {user?.full_name || user?.email}.</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link href="/notifications">
            <Button variant="outline" className="border-white/50 text-white hover:bg-white/10">Notifications</Button>
          </Link>
          <Link href="/consultant/consultations">
            <Button variant="outline" className="border-white/50 text-white hover:bg-white/10">Manage Consultations</Button>
          </Link>
          <Button variant="outline" className="border-white/50 text-white hover:bg-white/10" isLoading={loggingOut} onClick={handleLogout}>Sign Out</Button>
        </div>
      </header>

      <Card className="mb-6">
        <CardHeader>
          <CardTitle>Caseload and filters</CardTitle>
          <CardDescription>
            This list includes only applications assigned to your account. Student notes and internal admin notes are not shown.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSearch} className="grid gap-4 md:grid-cols-[1fr_15rem_auto_auto] md:items-end">
            <Input
              label="Search assigned students"
              type="search"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Name or email"
            />
            <div>
              <label htmlFor="application-status" className="mb-1.5 block text-sm font-medium text-gray-700">
                Application status
              </label>
              <select
                id="application-status"
                value={status}
                onChange={(event) => {
                  setPage(1);
                  setStatus(event.target.value as ConsultantApplicationApiRecord['status'] | '');
                  setLoading(true);
                  setErrorMessage('');
                  setReloadKey((key) => key + 1);
                }}
                className="w-full rounded-lg border border-gray-300 bg-white px-4 py-2.5 text-gray-900 focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-600"
              >
                <option value="">All statuses</option>
                {APPLICATION_STATUSES.map((applicationStatus) => (
                  <option key={applicationStatus} value={applicationStatus}>{formatStatus(applicationStatus)}</option>
                ))}
              </select>
            </div>
            <Button type="submit">Search</Button>
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setSearchInput('');
                setSearch('');
                setStatus('');
                setPage(1);
                setLoading(true);
                setErrorMessage('');
                setReloadKey((key) => key + 1);
              }}
            >
              Clear filters
            </Button>
          </form>
        </CardContent>
      </Card>

      {errorMessage ? (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-red-200 bg-red-50 p-4 text-red-800" role="alert">
          <p>{errorMessage}</p>
          <Button
            variant="outline"
            onClick={() => {
              setLoading(true);
              setErrorMessage('');
              setReloadKey((key) => key + 1);
            }}
          >
            Try Again
          </Button>
        </div>
      ) : loading ? (
        <p className="py-12 text-center text-gray-600" role="status">Loading assigned applications…</p>
      ) : applications?.count === 0 ? (
        <p className="rounded-lg bg-white p-8 text-center text-gray-600">
          No applications are currently assigned to your account.
        </p>
      ) : (
        <>
          <p className="mb-4 text-sm text-gray-600" aria-live="polite">
            {applications?.count ?? 0} assigned application{applications?.count === 1 ? '' : 's'}
          </p>
          <div className="space-y-4">
            {applications?.results.map((application) => (
              <Card as="article" key={application.id}>
                <CardHeader className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <CardTitle>{application.target_name}</CardTitle>
                    <CardDescription>
                      {application.application_type === 'UNIVERSITY' ? 'University application' : 'Scholarship application'}
                      {application.program_name ? ` · ${application.program_name}` : ''}
                      {application.degree_level ? ` · ${application.degree_level}` : ''}
                    </CardDescription>
                  </div>
                  <span className="rounded-full bg-primary-50 px-3 py-1 text-sm font-medium text-primary-800">
                    {formatStatus(application.status)}
                  </span>
                </CardHeader>
                <CardContent className="grid gap-3 text-sm text-gray-700 sm:grid-cols-2 lg:grid-cols-4">
                  <p><span className="font-semibold">Student:</span> {application.student_name || 'Name not provided'}</p>
                  <p><span className="font-semibold">Email:</span> {application.student_email}</p>
                  <p><span className="font-semibold">Deadline:</span> {formatDate(application.deadline_date)}</p>
                  <p><span className="font-semibold">Last updated:</span> {formatDate(application.updated_at)}</p>
                </CardContent>
                <CardContent className="border-t border-gray-100">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-semibold text-gray-900">Application documents</p>
                      <p className="mt-1 text-sm text-gray-600">View files the student attached to this application.</p>
                    </div>
                    <Button
                      variant="outline"
                      isLoading={loadingDocumentsId === application.id}
                      onClick={() => toggleApplicationDocuments(application.id)}
                    >
                      {expandedDocumentsId === application.id ? 'Hide documents' : 'View documents'}
                    </Button>
                  </div>
                  {expandedDocumentsId === application.id && (
                    <div className="mt-4">
                      {documentErrors[application.id] ? (
                        <div className="flex flex-wrap items-center justify-between gap-3" role="alert">
                          <p className="text-sm text-red-700">{documentErrors[application.id]}</p>
                          <Button
                            size="sm"
                            variant="outline"
                            isLoading={loadingDocumentsId === application.id}
                            onClick={() => void loadApplicationDocuments(application.id)}
                          >
                            Try Again
                          </Button>
                        </div>
                      ) : loadingDocumentsId === application.id ? (
                        <p className="text-sm text-gray-600" role="status">Loading application documents…</p>
                      ) : documentsByApplication[application.id]?.length ? (
                        <ul className="divide-y divide-gray-100">
                          {documentsByApplication[application.id].map((documentRecord) => (
                            <li key={documentRecord.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                              <div>
                                <p className="font-medium text-gray-900">{documentRecord.title}</p>
                                <p className="mt-1 text-sm text-gray-600">
                                  {documentRecord.document_type.replaceAll('_', ' ')} · {documentRecord.status}
                                  {documentRecord.is_confidential ? ' · Confidential' : ''}
                                </p>
                                {documentDownloadErrors[documentRecord.id] && (
                                  <p className="mt-1 text-sm text-red-700" role="alert">
                                    {documentDownloadErrors[documentRecord.id]}
                                  </p>
                                )}
                              </div>
                              <Button
                                size="sm"
                                variant="outline"
                                isLoading={downloadingDocumentId === documentRecord.id}
                                onClick={() => void handleDocumentDownload(documentRecord)}
                              >
                                Download
                              </Button>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-sm text-gray-600">No documents are attached to this application.</p>
                      )}
                    </div>
                  )}
                </CardContent>
                {application.status === 'SUBMITTED' && (
                  <CardContent className="border-t border-gray-100">
                    <label
                      htmlFor={`review-note-${application.id}`}
                      className="mb-1.5 block text-sm font-medium text-gray-700"
                    >
                      Note for the student (optional)
                    </label>
                    <textarea
                      id={`review-note-${application.id}`}
                      value={reviewNotes[application.id] ?? ''}
                      maxLength={500}
                      rows={2}
                      onChange={(event) => setReviewNotes((current) => ({
                        ...current,
                        [application.id]: event.target.value,
                      }))}
                      className="w-full rounded-lg border border-gray-300 bg-white px-4 py-2.5 text-gray-900 focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-600"
                    />
                    {reviewErrors[application.id] && (
                      <p className="mt-2 text-sm text-red-700" role="alert">{reviewErrors[application.id]}</p>
                    )}
                    <Button
                      className="mt-3"
                      isLoading={updatingReviewId === application.id}
                      disabled={Boolean(updatingReviewId && updatingReviewId !== application.id)}
                      onClick={() => handleStartReview(application.id)}
                    >
                      Start Review
                    </Button>
                  </CardContent>
                )}
              </Card>
            ))}
          </div>
          <div className="mt-6 flex items-center justify-between">
            <Button
              variant="outline"
              disabled={!applications?.previous}
              onClick={() => {
                setPage((current) => Math.max(1, current - 1));
                setLoading(true);
                setErrorMessage('');
              }}
            >
              Previous
            </Button>
            <span className="text-sm text-gray-600">Page {page}</span>
            <Button
              variant="outline"
              disabled={!applications?.next}
              onClick={() => {
                setPage((current) => current + 1);
                setLoading(true);
                setErrorMessage('');
              }}
            >
              Next
            </Button>
          </div>
        </>
      )}
    </>
  );

  return (
    <div className="flex min-h-screen flex-col">
      <Navigation />
      <main id="main-content" tabIndex={-1} className="flex-1 bg-gray-50 px-4 py-12 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-5xl">{content}</div>
      </main>
      <Footer />
    </div>
  );
}
