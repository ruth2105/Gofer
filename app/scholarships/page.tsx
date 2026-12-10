'use client';

import { FormEvent, useState, useEffect, useSyncExternalStore } from 'react';
import Link from 'next/link';
import { Navigation } from '@/components/layout/Navigation';
import { Footer } from '@/components/layout/Footer';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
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

type FilterFormValues = {
  search: string;
  country: string;
  provider: string;
  nationality: string;
  type: string;
  level: string;
  program_type: string;
  provider_type: string;
  funding_type: string;
  field: string;
  english_test: string;
  open_to_international: string;
  closing_soon: string;
  newly_added: string;
  application_fee: string;
  accommodation_provided: string;
  travel_support: string;
  health_insurance: string;
  minimum_gpa_at_most: string;
  minimum_stipend: string;
  minimum_tuition_coverage: string;
  eligible_age: string;
  student_experience_years: string;
  deadline_after: string;
  deadline_before: string;
  status: string;
  ordering: string;
};

const EMPTY_FILTERS: FilterFormValues = {
  search: '',
  country: '',
  provider: '',
  nationality: '',
  type: '',
  level: '',
  program_type: '',
  provider_type: '',
  funding_type: '',
  field: '',
  english_test: '',
  open_to_international: '',
  closing_soon: '',
  newly_added: '',
  application_fee: '',
  accommodation_provided: '',
  travel_support: '',
  health_insurance: '',
  minimum_gpa_at_most: '',
  minimum_stipend: '',
  minimum_tuition_coverage: '',
  eligible_age: '',
  student_experience_years: '',
  deadline_after: '',
  deadline_before: '',
  status: '',
  ordering: 'application_deadline',
};

function getInitialFilters(): FilterFormValues {
  if (typeof window === 'undefined' || !window.location.search) return EMPTY_FILTERS;

  const params = new URLSearchParams(window.location.search);
  const filters = { ...EMPTY_FILTERS };
  const directKeys: Array<keyof FilterFormValues> = [
    'search',
    'country',
    'provider',
    'nationality',
    'type',
    'level',
    'program_type',
    'provider_type',
    'funding_type',
    'field',
    'english_test',
    'open_to_international',
    'closing_soon',
    'newly_added',
    'accommodation_provided',
    'travel_support',
    'health_insurance',
    'minimum_gpa_at_most',
    'minimum_stipend',
    'minimum_tuition_coverage',
    'eligible_age',
    'student_experience_years',
    'deadline_after',
    'deadline_before',
    'status',
    'ordering',
  ];
  for (const key of directKeys) {
    const value = params.get(key);
    if (value !== null) filters[key] = value;
  }
  if (params.get('no_english_test') === 'true') filters.english_test = 'NONE';
  const applicationFee = params.get('has_application_fee');
  if (applicationFee === 'true') filters.application_fee = 'PAID';
  if (applicationFee === 'false') filters.application_fee = 'FREE';
  return filters;
}

const FILTER_LABELS: Record<keyof FilterFormValues, string> = {
  search: 'Search',
  country: 'Country',
  provider: 'Provider',
  nationality: 'Eligible nationality',
  type: 'Scholarship type',
  level: 'Study level',
  program_type: 'Program type',
  provider_type: 'Provider category',
  funding_type: 'Funding',
  field: 'Field of study',
  english_test: 'English test',
  open_to_international: 'Open to all nationalities',
  closing_soon: 'Closing soon',
  newly_added: 'Recently added',
  application_fee: 'Application fee',
  accommodation_provided: 'Accommodation',
  travel_support: 'Travel support',
  health_insurance: 'Health insurance',
  minimum_gpa_at_most: 'Maximum GPA requirement',
  minimum_stipend: 'Minimum monthly stipend',
  minimum_tuition_coverage: 'Minimum tuition coverage',
  eligible_age: 'Applicant age',
  student_experience_years: 'Work experience',
  deadline_after: 'Deadline after',
  deadline_before: 'Deadline before',
  status: 'Application status',
  ordering: 'Sort',
};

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
  const [draftFilterState, setDraftFilters] = useState<FilterFormValues>(getInitialFilters);
  const [page, setPage] = useState(1);
  const [appliedFilterState, setAppliedFilters] = useState<FilterFormValues>(getInitialFilters);
  const mounted = useSyncExternalStore(
    subscribeToNothing,
    getClientSnapshot,
    getServerSnapshot
  );
  const draftFilters = mounted ? draftFilterState : EMPTY_FILTERS;
  const appliedFilters = mounted ? appliedFilterState : EMPTY_FILTERS;

  useEffect(() => {
    let active = true;
    getScholarshipPage({
      page,
      search: appliedFilters.search || undefined,
      country: appliedFilters.country || undefined,
      provider: appliedFilters.provider || undefined,
      nationality: appliedFilters.nationality || undefined,
      type: appliedFilters.type || undefined,
      level: appliedFilters.level || undefined,
      program_type: appliedFilters.program_type || undefined,
      provider_type: appliedFilters.provider_type || undefined,
      funding_type: appliedFilters.funding_type || undefined,
      field: appliedFilters.field || undefined,
      english_test: ['IELTS', 'TOEFL', 'DUOLINGO'].includes(appliedFilters.english_test)
        ? appliedFilters.english_test
        : undefined,
      no_english_test: appliedFilters.english_test === 'NONE' ? true : undefined,
      open_to_international: appliedFilters.open_to_international
        ? appliedFilters.open_to_international === 'true'
        : undefined,
      closing_soon: appliedFilters.closing_soon
        ? appliedFilters.closing_soon === 'true'
        : undefined,
      newly_added: appliedFilters.newly_added
        ? appliedFilters.newly_added === 'true'
        : undefined,
      has_application_fee: appliedFilters.application_fee
        ? appliedFilters.application_fee === 'PAID'
        : undefined,
      accommodation_provided: appliedFilters.accommodation_provided
        ? appliedFilters.accommodation_provided === 'true'
        : undefined,
      travel_support: appliedFilters.travel_support
        ? appliedFilters.travel_support === 'true'
        : undefined,
      health_insurance: appliedFilters.health_insurance
        ? appliedFilters.health_insurance === 'true'
        : undefined,
      minimum_gpa_at_most: appliedFilters.minimum_gpa_at_most
        ? Number(appliedFilters.minimum_gpa_at_most)
        : undefined,
      minimum_stipend: appliedFilters.minimum_stipend
        ? Number(appliedFilters.minimum_stipend)
        : undefined,
      minimum_tuition_coverage: appliedFilters.minimum_tuition_coverage
        ? Number(appliedFilters.minimum_tuition_coverage)
        : undefined,
      eligible_age: appliedFilters.eligible_age
        ? Number(appliedFilters.eligible_age)
        : undefined,
      student_experience_years: appliedFilters.student_experience_years
        ? Number(appliedFilters.student_experience_years)
        : undefined,
      deadline_after: appliedFilters.deadline_after || undefined,
      deadline_before: appliedFilters.deadline_before || undefined,
      status: appliedFilters.status || undefined,
      ordering: appliedFilters.ordering || undefined,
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
  }, [appliedFilters, page, retryCount]);

  useEffect(() => {
    if (process.env.NODE_ENV !== 'development') return;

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
  }, []);

  const submitFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPage(1);
    setLoading(true);
    setLoadError(false);
    setLoadErrorMessage('');
    setAppliedFilters(Object.fromEntries(
      Object.entries(draftFilters).map(([key, value]) => [key, value.trim()])
    ) as FilterFormValues);
  };

  const clearFilters = () => {
    setDraftFilters(EMPTY_FILTERS);
    setAppliedFilters(EMPTY_FILTERS);
    setPage(1);
    setLoading(true);
    setLoadError(false);
    setLoadErrorMessage('');
  };

  const updateFilter = (key: keyof FilterFormValues, value: string) => {
    setDraftFilters((current) => ({ ...current, [key]: value }));
  };

  const activeFilters = Object.entries(appliedFilters).filter(
    ([key, value]) => key !== 'ordering' && Boolean(value)
  ) as Array<[keyof FilterFormValues, string]>;

  const removeFilter = (key: keyof FilterFormValues) => {
    setDraftFilters((current) => ({ ...current, [key]: '' }));
    setAppliedFilters((current) => ({ ...current, [key]: '' }));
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
      
      {/* Header */}
      <section className="bg-primary-900 text-white py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <Award className="mx-auto mb-4 text-brand-gold" size={48} />
            <h1 className="text-4xl md:text-5xl font-bold mb-4">
              Scholarship Database
            </h1>
            <p className="text-xl text-gray-200 max-w-2xl mx-auto">
              Browse official Erasmus Mundus programme references. Funding, eligibility, and application dates vary and are not confirmed for each listing.
            </p>
          </div>
        </div>
      </section>

      {/* Filters */}
      <section className="bg-white shadow-md sticky top-16 z-30" aria-label="Scholarship search filters">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <form onSubmit={submitFilters} className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" size={20} />
                <Input
                  type="text"
                  label="Search scholarships"
                  placeholder="Search scholarships..."
                  value={draftFilters.search}
                  onChange={(e) => updateFilter('search', e.target.value)}
                  className="pl-10"
                />
              </div>
            </div>
            <Input
              label="Country"
              type="search"
              placeholder="Any country"
              value={draftFilters.country}
              onChange={(e) => updateFilter('country', e.target.value)}
            />
            <Input
              label="University or provider"
              type="search"
              placeholder="Any provider"
              value={draftFilters.provider}
              onChange={(e) => updateFilter('provider', e.target.value)}
            />
            <Input
              label="Eligible nationality (ISO code)"
              type="search"
              placeholder="Any nationality, e.g. ET"
              value={draftFilters.nationality}
              onChange={(e) => updateFilter('nationality', e.target.value)}
            />
            <Input
              label="Field of study"
              type="search"
              placeholder="Exact field, e.g. Engineering"
              value={draftFilters.field}
              onChange={(e) => updateFilter('field', e.target.value)}
            />
            <Select
              label="Scholarship type"
              value={draftFilters.type}
              onChange={(e) => updateFilter('type', e.target.value)}
              options={[
                { value: '', label: 'All types' },
                { value: 'FULL', label: 'Full Scholarship' },
                { value: 'PARTIAL', label: 'Partial Scholarship' },
                { value: 'MERIT', label: 'Merit-Based Scholarship' },
                { value: 'NEED', label: 'Need-Based Scholarship' },
                { value: 'RESEARCH', label: 'Research Scholarship' },
                { value: 'ATHLETIC', label: 'Athletic Scholarship' },
              ]}
            />
            <Select
              label="Study level"
              value={draftFilters.level}
              onChange={(e) => updateFilter('level', e.target.value)}
              options={[
                { value: '', label: 'All levels' },
                { value: 'UNDERGRADUATE', label: 'Undergraduate' },
                { value: 'GRADUATE', label: 'Graduate' },
                { value: 'POSTGRADUATE', label: 'Postgraduate' },
                { value: 'DOCTORATE', label: 'PhD' },
                { value: 'POSTDOCTORAL', label: 'Postdoctoral' },
                { value: 'ALL', label: 'All degree levels' },
              ]}
            />
            <Select
              label="Program category"
              value={draftFilters.program_type}
              onChange={(e) => updateFilter('program_type', e.target.value)}
              options={[
                { value: '', label: 'All program categories' },
                { value: 'UNKNOWN', label: 'Not confirmed' },
                { value: 'GENERAL', label: 'General scholarship' },
                { value: 'RESEARCH', label: 'Research' },
                { value: 'EXCHANGE', label: 'Exchange program' },
                { value: 'SHORT_COURSE', label: 'Short course or training' },
                { value: 'SUMMER_SCHOOL', label: 'Summer school' },
                { value: 'WINTER_SCHOOL', label: 'Winter school' },
                { value: 'FELLOWSHIP', label: 'Fellowship' },
                { value: 'FIELD_SPECIFIC', label: 'Field-specific' },
              ]}
            />
            <Select
              label="Funding"
              value={draftFilters.funding_type}
              onChange={(e) => updateFilter('funding_type', e.target.value)}
              options={[
                { value: '', label: 'Any funding type' },
                { value: 'FULLY_FUNDED', label: 'Fully funded' },
                { value: 'PARTIALLY_FUNDED', label: 'Partially funded' },
                { value: 'TUITION_ONLY', label: 'Tuition support' },
                { value: 'STIPEND_ONLY', label: 'Stipend support' },
              ]}
            />
            <Select
              label="Provider category"
              value={draftFilters.provider_type}
              onChange={(e) => updateFilter('provider_type', e.target.value)}
              options={[
                { value: '', label: 'Any provider' },
                { value: 'GOVERNMENT', label: 'Government' },
                { value: 'UNIVERSITY', label: 'University' },
                { value: 'INTERNATIONAL_ORGANIZATION', label: 'International organization' },
                { value: 'FOUNDATION', label: 'Foundation or nonprofit' },
                { value: 'PRIVATE_COMPANY', label: 'Private company' },
                { value: 'RESEARCH_INSTITUTE', label: 'Research institution' },
                { value: 'EMBASSY', label: 'Embassy or bilateral program' },
              ]}
            />
            <Select
              label="English test"
              value={draftFilters.english_test}
              onChange={(e) => updateFilter('english_test', e.target.value)}
              options={[
                { value: '', label: 'Any test requirement' },
                { value: 'NONE', label: 'No English test required' },
                { value: 'IELTS', label: 'IELTS' },
                { value: 'TOEFL', label: 'TOEFL' },
                { value: 'DUOLINGO', label: 'Duolingo English Test' },
              ]}
            />
            <Select
              label="Application status"
              value={draftFilters.status}
              onChange={(e) => updateFilter('status', e.target.value)}
              options={[
                { value: '', label: 'Any current status' },
                { value: 'OPEN', label: 'Open' },
                { value: 'UPCOMING', label: 'Upcoming' },
              ]}
            />
            <Select
              label="Open to all nationalities"
              value={draftFilters.open_to_international}
              onChange={(e) => updateFilter('open_to_international', e.target.value)}
              options={[
                { value: '', label: 'Any eligibility' },
                { value: 'true', label: 'Confirmed for all nationalities' },
                { value: 'false', label: 'Not confirmed for all nationalities' },
              ]}
            />
            <Select
              label="Deadline timing"
              value={draftFilters.closing_soon}
              onChange={(e) => updateFilter('closing_soon', e.target.value)}
              options={[
                { value: '', label: 'Any deadline' },
                { value: 'true', label: 'Closing in 30 days' },
                { value: 'false', label: 'Not closing in 30 days' },
              ]}
            />
            <Select
              label="Recently added"
              value={draftFilters.newly_added}
              onChange={(e) => updateFilter('newly_added', e.target.value)}
              options={[
                { value: '', label: 'Any listing date' },
                { value: 'true', label: 'Added in the last 30 days' },
                { value: 'false', label: 'Added earlier' },
              ]}
            />
            <Select
              label="Application fee"
              value={draftFilters.application_fee}
              onChange={(e) => updateFilter('application_fee', e.target.value)}
              options={[
                { value: '', label: 'Any fee status' },
                { value: 'FREE', label: 'No fee (confirmed)' },
                { value: 'PAID', label: 'Fee required' },
              ]}
            />
            <Input
              label="Maximum GPA requirement"
              type="number"
              min="0"
              max="4"
              step="0.01"
              value={draftFilters.minimum_gpa_at_most}
              onChange={(e) => updateFilter('minimum_gpa_at_most', e.target.value)}
            />
            <Input
              label="Minimum monthly stipend"
              type="number"
              min="0"
              step="1"
              value={draftFilters.minimum_stipend}
              onChange={(e) => updateFilter('minimum_stipend', e.target.value)}
            />
            <Input
              label="Minimum tuition coverage (%)"
              type="number"
              min="0"
              max="100"
              step="1"
              value={draftFilters.minimum_tuition_coverage}
              onChange={(e) => updateFilter('minimum_tuition_coverage', e.target.value)}
            />
            <Input
              label="Applicant age"
              type="number"
              min="0"
              max="120"
              value={draftFilters.eligible_age}
              onChange={(e) => updateFilter('eligible_age', e.target.value)}
            />
            <Input
              label="Work experience (years)"
              type="number"
              min="0"
              max="80"
              value={draftFilters.student_experience_years}
              onChange={(e) => updateFilter('student_experience_years', e.target.value)}
            />
            <Input
              label="Deadline after"
              type="date"
              value={draftFilters.deadline_after}
              onChange={(e) => updateFilter('deadline_after', e.target.value)}
            />
            <Input
              label="Deadline before"
              type="date"
              value={draftFilters.deadline_before}
              onChange={(e) => updateFilter('deadline_before', e.target.value)}
            />
            <Select
              label="Accommodation"
              value={draftFilters.accommodation_provided}
              onChange={(e) => updateFilter('accommodation_provided', e.target.value)}
              options={[
                { value: '', label: 'Any accommodation status' },
                { value: 'true', label: 'Provided' },
                { value: 'false', label: 'Not provided' },
              ]}
            />
            <Select
              label="Travel support"
              value={draftFilters.travel_support}
              onChange={(e) => updateFilter('travel_support', e.target.value)}
              options={[
                { value: '', label: 'Any travel status' },
                { value: 'true', label: 'Provided' },
                { value: 'false', label: 'Not provided' },
              ]}
            />
            <Select
              label="Health insurance"
              value={draftFilters.health_insurance}
              onChange={(e) => updateFilter('health_insurance', e.target.value)}
              options={[
                { value: '', label: 'Any insurance status' },
                { value: 'true', label: 'Provided' },
                { value: 'false', label: 'Not provided' },
              ]}
            />
            <Select
              label="Sort results"
              value={draftFilters.ordering}
              onChange={(event) => {
                updateFilter('ordering', event.target.value);
                setAppliedFilters((current) => ({
                  ...current,
                  ordering: event.target.value,
                }));
                setPage(1);
                setLoading(true);
                setLoadError(false);
                setLoadErrorMessage('');
              }}
              options={[
                { value: 'application_deadline', label: 'Soonest deadline' },
                { value: '-application_deadline', label: 'Latest deadline' },
                { value: '-created_at', label: 'Recently added' },
                { value: '-monthly_stipend_amount', label: 'Highest stipend' },
                { value: '-tuition_coverage_percent', label: 'Highest tuition coverage' },
              ]}
            />
            <div className="flex items-end gap-2 sm:col-span-2 lg:col-span-4">
              <Button type="submit">Apply filters</Button>
              <Button type="button" variant="outline" onClick={clearFilters}>Clear all</Button>
            </div>
          </form>
          {activeFilters.length > 0 && (
            <div className="mt-4 flex flex-wrap items-center gap-2" aria-label="Active filters">
              {activeFilters.map(([key, value]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => removeFilter(key)}
                  className="rounded-full border border-gray-300 bg-gray-50 px-3 py-1 text-sm text-gray-800 hover:bg-gray-100"
                  aria-label={`Remove ${FILTER_LABELS[key]} filter`}
                >
                  {FILTER_LABELS[key]}: {value} <span aria-hidden="true">×</span>
                </button>
              ))}
            </div>
          )}
          <div className="mt-4 text-sm text-gray-600" aria-live="polite">
            {loading ? 'Loading scholarships…' : `Showing ${scholarships.length} of ${totalCount} scholarships`}
          </div>
        </div>
      </section>

      <nav className="bg-white py-4" aria-label="Scholarship collections">
        <div className="mx-auto flex max-w-7xl flex-wrap gap-3 px-4 sm:px-6 lg:px-8">
          <Link className="text-sm font-medium text-primary-800 underline" href="/scholarships">All scholarships</Link>
          <Link className="text-sm font-medium text-primary-800 underline" href="/scholarships?funding_type=FULLY_FUNDED">Fully funded</Link>
          <Link className="text-sm font-medium text-primary-800 underline" href="/scholarships?open_to_international=true">Open to international students</Link>
          <Link className="text-sm font-medium text-primary-800 underline" href="/scholarships?no_english_test=true">Without an English test</Link>
          <Link className="text-sm font-medium text-primary-800 underline" href="/scholarships?nationality=ET">For Ethiopian students</Link>
          <Link className="text-sm font-medium text-primary-800 underline" href="/scholarships?closing_soon=true">Closing soon</Link>
          <Link className="text-sm font-medium text-primary-800 underline" href="/scholarships?newly_added=true">Recently added</Link>
        </div>
      </nav>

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
                title={activeFilters.length > 0 ? 'No scholarships found' : 'No programme references are available right now'}
                description={activeFilters.length > 0
                  ? 'No published scholarships match these filters. Adjust your search or clear the filters.'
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
                          <p className="text-sm font-semibold text-gray-700">Coverage:</p>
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
                          aria-label={`Open official application for ${scholarship.title}`}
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
          {!loadError && !loading && process.env.NODE_ENV === 'development' && activeFilters.length === 0 && (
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
            Gofer Exam may offer application guidance. Confirm the current consultation scope and fees before engaging a service.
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
