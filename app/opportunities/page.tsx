'use client';

import { FormEvent, useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowRight, CalendarDays, ExternalLink, MapPin } from 'lucide-react';

import { Footer } from '@/components/layout/Footer';
import { Navigation } from '@/components/layout/Navigation';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { FeedbackState } from '@/components/ui/FeedbackState';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import {
  api,
  OpportunityApiRecord,
  PaginatedResponse,
} from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';

const CATEGORY_OPTIONS: Array<{
  value: OpportunityApiRecord['category'];
  label: string;
}> = [
  { value: 'JOB', label: 'Jobs' },
  { value: 'INTERNSHIP', label: 'Internships' },
  { value: 'FELLOWSHIP', label: 'Fellowships' },
  { value: 'EXCHANGE', label: 'Exchange programs' },
  { value: 'TRAINING', label: 'Training' },
  { value: 'RESEARCH', label: 'Research' },
  { value: 'COMPETITION', label: 'Competitions' },
  { value: 'GRANT', label: 'Grants' },
  { value: 'OTHER', label: 'Other opportunities' },
];

type OpportunityFilters = {
  search: string;
  category: OpportunityApiRecord['category'] | '';
  level: OpportunityApiRecord['level'] | '';
  ordering: string;
};

function formatLabel(value: string): string {
  return value
    .replaceAll('_', ' ')
    .toLocaleLowerCase()
    .replace(/(^|\s)\S/g, (letter) => letter.toLocaleUpperCase());
}

function formatDeadline(value: string | null): string {
  if (!value) return 'No deadline listed';
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return 'Deadline not available';
  return new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(date);
}

export default function OpportunitiesPage({
  category,
}: {
  category?: 'JOB' | 'INTERNSHIP';
}) {
  const [results, setResults] = useState<PaginatedResponse<OpportunityApiRecord> | null>(null);
  const [filters, setFilters] = useState<OpportunityFilters>({
    search: '',
    category: category ?? '',
    level: '',
    ordering: 'title',
  });
  const [searchInput, setSearchInput] = useState('');
  const [categoryInput, setCategoryInput] = useState<OpportunityFilters['category']>(category ?? '');
  const [levelInput, setLevelInput] = useState<OpportunityFilters['level']>('');
  const [orderingInput, setOrderingInput] = useState('title');
  const [page, setPage] = useState(1);
  const [requestKey, setRequestKey] = useState(0);
  const [retryKey, setRetryKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');

  useEffect(() => {
    let active = true;
    api.opportunities.list({
      page,
      search: filters.search || undefined,
      category: filters.category || undefined,
      level: filters.level || undefined,
      ordering: filters.ordering || undefined,
    })
      .then((response) => {
        if (active) setResults(response);
      })
      .catch((error: unknown) => {
        if (active) {
          setErrorMessage(getApiErrorMessage(error, 'Opportunities could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [filters, page, requestKey, retryKey]);

  const submitFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFilters({
      search: searchInput.trim(),
      category: category ?? categoryInput,
      level: levelInput,
      ordering: orderingInput,
    });
    setPage(1);
    setLoading(true);
    setErrorMessage('');
    setRequestKey((key) => key + 1);
  };

  const clearFilters = () => {
    setSearchInput('');
    setCategoryInput(category ?? '');
    setLevelInput('');
    setOrderingInput('title');
    setFilters({
      search: '',
      category: category ?? '',
      level: '',
      ordering: 'title',
    });
    setPage(1);
    setLoading(true);
    setErrorMessage('');
    setRequestKey((key) => key + 1);
  };

  const retry = () => {
    setLoading(true);
    setErrorMessage('');
    setRetryKey((key) => key + 1);
  };

  const changePage = (nextPage: number) => {
    setPage(nextPage);
    setLoading(true);
    setErrorMessage('');
  };

  return (
    <div className="flex min-h-screen flex-col">
      <Navigation />
      <main id="main-content" tabIndex={-1} className="flex-1 bg-gray-50">
        <section className="bg-primary-900 py-14 text-white sm:py-18">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <p className="mb-3 text-sm font-semibold uppercase tracking-[0.14em] text-brand-gold">
              Learn. Prepare. Apply. Achieve.
            </p>
            <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
              {category === 'JOB' ? 'Jobs' : category === 'INTERNSHIP' ? 'Internships' : 'Opportunities'}
            </h1>
            <p className="mt-4 max-w-2xl text-lg leading-relaxed text-gray-200">
              {category === 'JOB'
                ? 'Job listings are not currently available in the connected official programme catalogue.'
                : category === 'INTERNSHIP'
                  ? 'Internship listings are not currently available in the connected official programme catalogue.'
                  : 'Explore the official EACEA Erasmus Mundus programme catalogue. Funding, eligibility, and application dates vary; confirm current details on each programme website.'}
            </p>
          </div>
        </section>

        <section className="border-b border-gray-200 bg-white py-6" aria-label="Opportunity filters">
          <form
            onSubmit={submitFilters}
            className="mx-auto grid max-w-7xl gap-4 px-4 sm:px-6 md:grid-cols-2 lg:grid-cols-4 lg:items-end lg:px-8"
          >
            <Input
              label="Search opportunities"
              type="search"
              placeholder="Title, organization, or keyword"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
            />
            {!category && (
              <Select
                label="Category"
                value={categoryInput}
                onChange={(event) => setCategoryInput(event.target.value as OpportunityFilters['category'])}
                options={[
                  { value: '', label: 'All categories' },
                  ...CATEGORY_OPTIONS,
                ]}
              />
            )}
            <Select
              label="Education level"
              value={levelInput}
              onChange={(event) => setLevelInput(event.target.value as OpportunityFilters['level'])}
              options={[
                { value: '', label: 'Any level' },
                { value: 'HIGH_SCHOOL', label: 'High school' },
                { value: 'UNDERGRADUATE', label: 'Undergraduate' },
                { value: 'GRADUATE', label: 'Graduate' },
                { value: 'POSTGRADUATE', label: 'Postgraduate' },
                { value: 'DOCTORATE', label: 'Doctorate' },
                { value: 'ALL_LEVELS', label: 'All levels' },
              ]}
            />
            <Select
              label="Sort by programme name"
              value={orderingInput}
              onChange={(event) => setOrderingInput(event.target.value)}
              options={[
                { value: 'title', label: 'A to Z' },
                { value: '-title', label: 'Z to A' },
              ]}
            />
            <Button type="submit" className="w-full lg:w-auto">
              Apply filters
            </Button>
            <Button type="button" variant="outline" onClick={clearFilters} className="w-full lg:w-auto">
              Clear
            </Button>
          </form>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          {loading ? (
            <FeedbackState
              variant="loading"
              title="Loading opportunities"
              description="Fetching current published listings."
            />
          ) : errorMessage ? (
            <div>
              <FeedbackState
                variant="error"
                title="Opportunities could not be loaded"
                description={errorMessage}
              />
              <Button className="mt-4" onClick={retry}>Try again</Button>
            </div>
          ) : !results?.count ? (
            <div>
              <FeedbackState
                variant="empty"
                title={category === 'JOB'
                  ? 'No job listings are available yet'
                  : category === 'INTERNSHIP'
                    ? 'No internship listings are available yet'
                    : 'No programme listings found'}
                description={category
                  ? 'The live catalogue currently provides Erasmus Mundus postgraduate programme references, not job or internship listings.'
                  : 'No programmes match your search. Try another keyword or clear the filters.'}
              />
              {category && (
                <Link
                  href="/opportunities"
                  className="mt-4 inline-flex font-semibold text-primary-700 underline underline-offset-2 hover:text-primary-900"
                >
                  Browse current programme references
                </Link>
              )}
            </div>
          ) : (
            <>
              <p className="mb-5 text-sm text-gray-600" aria-live="polite">
                Showing {results.results.length} of {results.count} official programme references
              </p>
              <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
                {results.results.map((opportunity) => (
                  <Card key={opportunity.id} as="article" className="flex h-full flex-col">
                    <CardHeader>
                      <div className="mb-3 flex flex-wrap gap-2">
                        <Badge variant="info">{formatLabel(opportunity.category)}</Badge>
                        {opportunity.listing_type === 'CATALOGUE_REFERENCE' ? (
                          <Badge variant="warning">Programme catalogue reference</Badge>
                        ) : (
                          <Badge variant={opportunity.status === 'CLOSED' ? 'default' : 'success'}>
                            {formatLabel(opportunity.status)}
                          </Badge>
                        )}
                        {opportunity.is_featured && <Badge variant="warning">Featured</Badge>}
                      </div>
                      <CardTitle className="text-lg">{opportunity.title}</CardTitle>
                      <p className="mt-1 text-sm font-medium text-gray-600">
                        {opportunity.organization}
                      </p>
                    </CardHeader>
                    <CardContent className="flex flex-1 flex-col">
                      <p className="line-clamp-3 text-sm leading-relaxed text-gray-700">
                        {opportunity.short_description || opportunity.description}
                      </p>
                      <div className="mt-4 space-y-2 text-sm text-gray-600">
                        {opportunity.country && (
                          <p className="flex items-center gap-2">
                            <MapPin size={16} aria-hidden="true" />
                            {opportunity.country}
                          </p>
                        )}
                        {opportunity.location && (
                          <p className="flex items-center gap-2">
                            <MapPin size={16} aria-hidden="true" />
                            {opportunity.location}
                          </p>
                        )}
                        {(opportunity.category === 'JOB' || opportunity.category === 'INTERNSHIP') && (
                          <p>
                            {opportunity.category === 'JOB'
                              ? opportunity.employment_type === 'UNKNOWN'
                                ? 'Employment type not confirmed'
                                : formatLabel(opportunity.employment_type)
                              : 'Internship'}
                            {' · '}
                            {opportunity.compensation_status === 'UNKNOWN'
                              ? 'Compensation not confirmed'
                              : formatLabel(opportunity.compensation_status)}
                          </p>
                        )}
                        <p className="flex items-center gap-2">
                          <CalendarDays size={16} aria-hidden="true" />
                          Deadline: {formatDeadline(opportunity.application_deadline)}
                        </p>
                      </div>
                      <div className="mt-auto flex flex-wrap items-center justify-between gap-3 pt-5">
                        <Link
                          href={`/opportunities/${encodeURIComponent(opportunity.slug)}`}
                          className="inline-flex items-center gap-1 font-semibold text-primary-700 hover:text-primary-900 focus:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold/30"
                        >
                          View details <ArrowRight size={16} aria-hidden="true" />
                        </Link>
                        {(opportunity.application_url || opportunity.official_website) && (
                          <a
                            href={opportunity.application_url || opportunity.official_website}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-sm text-gray-700 underline decoration-gray-400 underline-offset-2 hover:text-primary-700 focus:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold/30"
                          >
                            Official site <ExternalLink size={14} aria-hidden="true" />
                          </a>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
              {(results.next || results.previous) && (
                <nav className="mt-8 flex items-center justify-between gap-4" aria-label="Opportunity pages">
                  <Button
                    variant="outline"
                    disabled={!results.previous || loading}
                    onClick={() => changePage(page - 1)}
                  >
                    Previous
                  </Button>
                  <span className="text-sm text-gray-600">Page {page}</span>
                  <Button
                    variant="outline"
                    disabled={!results.next || loading}
                    onClick={() => changePage(page + 1)}
                  >
                    Next
                  </Button>
                </nav>
              )}
            </>
          )}
        </section>
      </main>
      <Footer />
    </div>
  );
}
