'use client';

import { FormEvent, useState, useEffect, useSyncExternalStore } from 'react';
import Link from 'next/link';
import { Navigation } from '@/components/layout/Navigation';
import { Footer } from '@/components/layout/Footer';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Search, Award, Calendar, MapPin, ExternalLink } from 'lucide-react';
import { api, ScholarshipSourcePreviewRecord } from '@/lib/api/client';
import { getScholarshipPage } from '@/lib/api/scholarships';
import { formatDate, calculateDaysUntil } from '@/lib/utils';
import { Scholarship } from '@/types';
import { FeedbackState } from '@/components/ui/FeedbackState';
import { getApiErrorMessage } from '@/lib/api/errors';

const subscribeToNothing = () => () => {};
const getClientSnapshot = () => true;
const getServerSnapshot = () => false;

type ScholarshipFilters = {
  search: string;
};

const EMPTY_FILTERS: ScholarshipFilters = { search: '' };

function getInitialFilters(): ScholarshipFilters {
  if (typeof window === 'undefined') return EMPTY_FILTERS;
  return { search: new URLSearchParams(window.location.search).get('search')?.trim() || '' };
}

function LocalScholarshipPreview({
  records,
  loading,
  errorMessage,
}: {
  records: ScholarshipSourcePreviewRecord[];
  loading: boolean;
  errorMessage: string;
}) {
  return (
    <section className="mt-10 space-y-6" aria-label="Local source review preview">
      <div>
        <h2 className="mb-3 text-2xl font-bold text-gray-900">Local development preview</h2>
        <p className="rounded-md border border-amber-300 bg-amber-50 p-4 text-sm font-medium text-amber-950" role="note">
          These collected source records are unverified and are not published scholarships. Program references may not be individual scholarship offers. Do not use them to apply.
        </p>
      </div>
      <div>
        <h3 className="mb-4 text-xl font-semibold text-gray-900">
          Collected source records awaiting review
        </h3>
        {loading ? (
          <p role="status" className="text-sm text-gray-600">Loading local source records…</p>
        ) : errorMessage ? (
          <p role="alert" className="text-sm text-red-700">{errorMessage}</p>
        ) : records.length === 0 ? (
          <p className="text-sm text-gray-600">No unverified source records are available in this local database.</p>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {records.map((record) => (
              <Card key={record.id} className="border-amber-200">
                <CardHeader>
                  <div className="mb-3 flex flex-wrap gap-2">
                    <Badge variant="warning">
                      {record.verification_status === 'DISCOVERED' ? 'Discovered' : 'Needs review'}
                    </Badge>
                    <Badge variant="info">
                      {record.record_kind === 'PROGRAM_REFERENCE'
                        ? 'Program reference'
                        : 'Scholarship source record'}
                    </Badge>
                  </div>
                  <CardTitle className="text-lg">{record.title}</CardTitle>
                  <CardDescription>
                    {record.source_name} · {record.organization}
                  </CardDescription>
                </CardHeader>
                <CardContent className="text-sm text-gray-600">
                  Deadline captured: {record.deadline || 'No deadline captured'}
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

export default function ScholarshipsPage() {
  const [scholarships, setScholarships] = useState<Scholarship[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [hasNextPage, setHasNextPage] = useState(false);
  const [hasPreviousPage, setHasPreviousPage] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [loadErrorMessage, setLoadErrorMessage] = useState('');
  const [previewRecords, setPreviewRecords] = useState<ScholarshipSourcePreviewRecord[]>([]);
  const [previewLoading, setPreviewLoading] = useState(process.env.NODE_ENV === 'development');
  const [previewErrorMessage, setPreviewErrorMessage] = useState('');
  const [retryCount, setRetryCount] = useState(0);
  const [draftFilterState, setDraftFilters] = useState<ScholarshipFilters>(getInitialFilters);
  const [page, setPage] = useState(1);
  const [appliedFilterState, setAppliedFilters] = useState<ScholarshipFilters>(getInitialFilters);
  const mounted = useSyncExternalStore(
    subscribeToNothing,
    getClientSnapshot,
    getServerSnapshot
  );
  const draftFilters = mounted ? draftFilterState : EMPTY_FILTERS;
  const appliedFilters = mounted ? appliedFilterState : EMPTY_FILTERS;

  useEffect(() => {
    if (!mounted) return;
    let active = true;
    getScholarshipPage({
      page,
      search: appliedFilters.search || undefined,
      ordering: 'name',
    })
      .then((response) => {
        if (active) {
          setScholarships(response.results);
          setTotalCount(response.count);
          setHasNextPage(Boolean(response.next));
          setHasPreviousPage(Boolean(response.previous));
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setLoadError(true);
          setLoadErrorMessage(getApiErrorMessage(error, 'Scholarships could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [mounted, appliedFilters, page, retryCount]);

  useEffect(() => {
    if (process.env.NODE_ENV !== 'development' || !mounted) return;

    let active = true;
    api.scholarships.previewRecords()
      .then((response) => {
        if (active) setPreviewRecords(response.results);
      })
      .catch((error: unknown) => {
        if (active) {
          setPreviewErrorMessage(
            getApiErrorMessage(error, 'Local source records could not be loaded.')
          );
        }
      })
      .finally(() => {
        if (active) setPreviewLoading(false);
      });

    return () => {
      active = false;
    };
  }, [mounted]);

  const submitFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPage(1);
    setLoading(true);
    setLoadError(false);
    setLoadErrorMessage('');
    setAppliedFilters({ search: draftFilters.search.trim() });
  };

  const clearFilters = () => {
    setDraftFilters(EMPTY_FILTERS);
    setAppliedFilters(EMPTY_FILTERS);
    setPage(1);
    setLoading(true);
    setLoadError(false);
    setLoadErrorMessage('');
  };

  const changePage = (nextPage: number) => {
    setPage(nextPage);
    setLoading(true);
    setLoadError(false);
    setLoadErrorMessage('');
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navigation />
      <main id="main-content" tabIndex={-1}>
      
      <section className="bg-primary-900 text-white py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <Award className="mx-auto mb-4 text-brand-gold" size={48} />
            <h1 className="text-4xl md:text-5xl font-bold mb-4">
              Erasmus Mundus programme catalogue
            </h1>
            <p className="text-xl text-gray-200 max-w-2xl mx-auto">
              Browse official programme references. Funding, eligibility, and application dates vary and must be confirmed with each programme.
            </p>
          </div>
        </div>
      </section>

      <section className="bg-white shadow-md" aria-label="Programme search">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <form onSubmit={submitFilters} className="mx-auto flex max-w-3xl flex-col gap-3 sm:flex-row sm:items-end">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-10 text-gray-400" size={20} aria-hidden="true" />
              <Input
                type="search"
                label="Search programmes"
                placeholder="Programme title or keyword"
                value={draftFilters.search}
                onChange={(event) => setDraftFilters({ search: event.target.value })}
                className="pl-10"
              />
            </div>
            <Button type="submit" className="sm:mb-0.5">Search</Button>
            <Button type="button" variant="outline" onClick={clearFilters} className="sm:mb-0.5">
              Clear
            </Button>
          </form>
          <div className="mt-4 text-sm text-gray-600" aria-live="polite">
            {loading ? 'Loading programmes…' : `Showing ${scholarships.length} of ${totalCount} programmes`}
          </div>
        </div>
      </section>

      {/* Scholarships Grid */}
      <section className="flex-1 py-12 bg-gray-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          {!loadError && !loading && scholarships.length > 0 && (
            <p className="mb-6 rounded-md border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950" role="note">
              These are official programme catalogue references, not confirmed scholarship awards.
              Funding, eligibility, and deadlines differ by programme; check the linked programme
              website before applying.
            </p>
          )}
          {loadError ? (
            <div className="text-center py-12" role="alert">
              <h3 className="text-xl font-semibold text-gray-700 mb-2">Scholarships could not be loaded</h3>
              <p className="text-gray-600 mb-4">{loadErrorMessage}</p>
              <Button
                variant="primary"
                onClick={() => {
                  setLoading(true);
                  setLoadError(false);
                  setLoadErrorMessage('');
                  setRetryCount((count) => count + 1);
                }}
              >
                Try Again
              </Button>
            </div>
          ) : loading ? (
            <p className="text-center py-12 text-gray-600" role="status">Loading scholarships…</p>
          ) : totalCount === 0 ? (
            <>
              <FeedbackState
                variant="empty"
                title={appliedFilters.search ? 'No programmes found' : 'No programme references are available right now'}
                description={appliedFilters.search
                  ? 'No catalogue programmes match that search. Try another keyword or clear the search.'
                  : 'The official programme catalogue is connected, but there are no source records to display right now. Check back later.'}
              />
            </>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {scholarships.map((scholarship) => {
                const daysLeft = mounted ? calculateDaysUntil(scholarship.deadline) : 0;
                const isUrgent = daysLeft > 0 && daysLeft <= 30;
                
                return (
                  <Card key={scholarship.id} hover className="h-full flex flex-col">
                    <CardHeader>
                      <div className="flex items-start justify-between mb-3">
                        {scholarship.programType === 'ERASMUS_MUNDUS_PROGRAM_REFERENCE' ? (
                          <Badge variant="warning">Programme catalogue reference</Badge>
                        ) : (
                          <Badge variant={scholarship.type === 'Full' ? 'success' : 'info'}>
                            {scholarship.type} Scholarship
                          </Badge>
                        )}
                        {scholarship.featured && (
                          <Badge variant="warning" className="ml-2">
                            ⭐ Featured
                          </Badge>
                        )}
                      </div>
                      <CardTitle className="text-lg">{scholarship.title}</CardTitle>
                      <CardDescription>{scholarship.provider}</CardDescription>
                    </CardHeader>
                    <CardContent className="flex-1">
                      <div className="space-y-3">
                        <div className="flex items-center text-sm text-gray-600">
                          <MapPin size={16} className="mr-2 text-primary-600 flex-shrink-0" />
                          {scholarship.country}
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-gray-700">Funding information:</p>
                          <p className="text-sm text-gray-600">{scholarship.amount}</p>
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-gray-700">Funding status:</p>
                          <p className="text-sm text-gray-600">
                            {!scholarship.fundingType || scholarship.fundingType === 'UNKNOWN'
                              ? 'Not confirmed'
                              : scholarship.fundingType.replaceAll('_', ' ').toLowerCase()}
                          </p>
                        </div>
                        {scholarship.monthlyStipendAmount && (
                          <div>
                            <p className="text-sm font-semibold text-gray-700">Monthly stipend:</p>
                            <p className="text-sm text-gray-600">
                              {scholarship.monthlyStipendAmount} {scholarship.stipendCurrency}
                            </p>
                          </div>
                        )}
                        {scholarship.tuitionCoveragePercent && (
                          <div>
                            <p className="text-sm font-semibold text-gray-700">Tuition coverage:</p>
                            <p className="text-sm text-gray-600">
                              {scholarship.tuitionCoveragePercent}%
                            </p>
                          </div>
                        )}
                        <div>
                          <p className="text-sm font-semibold text-gray-700">Level:</p>
                          <p className="text-sm text-gray-600">{scholarship.level}</p>
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-gray-700">Deadline:</p>
                          <div className="flex items-center">
                            <Calendar size={14} className="mr-1 text-gray-500" />
                            <p className="text-sm text-gray-600">
                              {scholarship.deadline
                                ? formatDate(scholarship.deadline)
                                : 'Not listed by source'}
                            </p>
                          </div>
                          {mounted && daysLeft > 0 && (
                            <Badge variant={isUrgent ? 'danger' : 'warning'} className="mt-1">
                              {daysLeft} days left
                            </Badge>
                          )}
                        </div>
                      </div>
                    </CardContent>
                    <CardFooter className="flex gap-2">
                      <Link href={`/scholarships/${scholarship.id}`} className="flex-1">
                        <Button variant="primary" className="w-full" size="sm">
                          View Details
                        </Button>
                      </Link>
                      {scholarship.applicationLink ? (
                        <a
                          href={scholarship.applicationLink}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex-shrink-0"
                          aria-label={`Open official programme website for ${scholarship.title}`}
                        >
                          <Button variant="outline" size="sm">
                            <ExternalLink size={16} />
                          </Button>
                        </a>
                      ) : (
                        <span className="text-xs text-gray-500">Application link not confirmed</span>
                      )}
                    </CardFooter>
                  </Card>
                );
              })}
            </div>
          )}
          {!loadError && !loading && process.env.NODE_ENV === 'development' && !appliedFilters.search && (
            <LocalScholarshipPreview
              records={previewRecords}
              loading={previewLoading}
              errorMessage={previewErrorMessage}
            />
          )}
          {!loadError && !loading && totalCount > 0 && (
            <nav className="mt-8 flex items-center justify-between" aria-label="Scholarship pages">
              <Button
                variant="outline"
                disabled={!hasPreviousPage}
                onClick={() => changePage(Math.max(1, page - 1))}
              >
                Previous
              </Button>
              <span className="text-sm text-gray-600">Page {page}</span>
              <Button
                variant="outline"
                disabled={!hasNextPage}
                onClick={() => changePage(page + 1)}
              >
                Next
              </Button>
            </nav>
          )}
        </div>
      </section>

      {/* CTA Section */}
      <section className="bg-primary-900 text-white py-12">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <h2 className="text-2xl md:text-3xl font-bold mb-4">
            Need Help with Scholarship Applications?
          </h2>
          <p className="text-lg text-gray-200 mb-6">
            Gofer Scholar may offer application guidance. Confirm the current consultation scope and fees before engaging a service.
          </p>
          <Link href="/contact">
            <Button variant="secondary" size="lg">
              Contact Us About a Consultation
            </Button>
          </Link>
        </div>
      </section>

      </main>
      <Footer />
    </div>
  );
}
