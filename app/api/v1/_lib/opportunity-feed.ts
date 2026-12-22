import type { OpportunityApiRecord } from '@/lib/api/client';

import type { ErasmusMundusProgram } from './eacea-catalogue';

export type OpportunityFeedSourceStatus = {
  django: 'available';
  eacea: 'available' | 'unavailable';
};

export type OpportunityFeedResponse = {
  count: number;
  next: string | null;
  previous: string | null;
  results: OpportunityApiRecord[];
  source_status: OpportunityFeedSourceStatus;
};

export function toCatalogueOpportunity(
  program: ErasmusMundusProgram,
  catalogueUrl: string,
): OpportunityApiRecord {
  return {
    id: `eacea-${program.id}`,
    slug: program.slug,
    title: program.title,
    short_description: (
      'Official Erasmus Mundus programme reference. Check the programme website for current '
      + 'funding, eligibility, and application details.'
    ),
    description: program.description,
    organization: 'European Education and Culture Executive Agency (EACEA)',
    country: '',
    location: '',
    category: 'EXCHANGE',
    listing_type: 'CATALOGUE_REFERENCE',
    level: 'POSTGRADUATE',
    eligibility: [],
    eligibility_scope: 'UNSPECIFIED',
    eligible_nationalities: [],
    excluded_nationalities: [],
    eligibility_notes: 'Eligibility varies by programme; check its official website.',
    benefits: [],
    documents_required: [],
    required_skills: [],
    employment_type: 'UNKNOWN',
    work_mode: 'UNKNOWN',
    compensation_status: 'UNKNOWN',
    compensation_amount: null,
    compensation_currency: '',
    compensation_period: '',
    duration: '',
    experience_requirement: '',
    minimum_experience_years: null,
    verified_sources: [{
      url: catalogueUrl,
      organization: 'EACEA Erasmus Mundus catalogue',
      verified_at: program.updatedAt,
      verified_by: 'EACEA RSS feed',
    }],
    application_deadline: null,
    application_url: program.programUrl,
    official_website: program.catalogueUrl,
    status: 'NOT_CONFIRMED',
    is_published: true,
    is_featured: false,
    created_at: program.updatedAt,
    updated_at: program.updatedAt,
  };
}

function normalizedTitle(value: string) {
  return value
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLocaleLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
}

function canonicalUrl(value: string | null | undefined) {
  if (!value) return '';
  try {
    const url = new URL(value);
    if (url.protocol !== 'https:' && url.protocol !== 'http:') return '';
    url.hash = '';
    url.search = '';
    url.pathname = url.pathname.replace(/\/+$/, '') || '/';
    return url.toString().replace(/\/$/, '');
  } catch {
    return '';
  }
}

function recordUrlKeys(record: OpportunityApiRecord) {
  const urls = [record.application_url];
  if (record.listing_type !== 'CATALOGUE_REFERENCE') {
    urls.push(record.official_website);
  }
  return urls
    .map(canonicalUrl)
    .filter(Boolean);
}

export function mergeOpportunitySources(
  djangoRecords: OpportunityApiRecord[],
  catalogueRecords: OpportunityApiRecord[],
) {
  const records: OpportunityApiRecord[] = djangoRecords.map((record) => ({
    ...record,
    listing_type: 'OPPORTUNITY',
  }));
  const slugs = new Set(records.map((record) => record.slug.toLocaleLowerCase()));
  const urls = new Set(records.flatMap(recordUrlKeys));
  const identities = new Set(
    records.map((record) =>
      `${normalizedTitle(record.title)}|${normalizedTitle(record.organization)}`),
  );
  const seenCatalogue = new Set<string>();

  for (const record of catalogueRecords) {
    const slug = record.slug.toLocaleLowerCase();
    const recordUrls = recordUrlKeys(record);
    const identity = (
      `${normalizedTitle(record.title)}|${normalizedTitle(record.organization)}`
    );
    if (
      slugs.has(slug)
      || recordUrls.some((url) => urls.has(url))
      || identities.has(identity)
      || recordUrls.some((url) => seenCatalogue.has(`url:${url}`))
      || seenCatalogue.has(`slug:${slug}`)
    ) {
      continue;
    }

    records.push(record);
    seenCatalogue.add(`slug:${slug}`);
    for (const url of recordUrls) seenCatalogue.add(`url:${url}`);
  }
  return records;
}

function filterCatalogueRecords(
  records: OpportunityApiRecord[],
  params: URLSearchParams,
) {
  const search = (params.get('search') || '').trim().toLocaleLowerCase();
  const category = params.get('category');
  const level = params.get('level') || params.get('education');
  const country = params.get('country');
  const status = params.get('status');
  const compensation = params.get('compensation_status') || params.get('funding');
  const employmentType = params.get('employment_type');
  const workMode = params.get('work_mode');
  const featured = params.get('is_featured');
  const hasNationalityFilter = params.has('nationality');

  return records.filter((record) => {
    if (hasNationalityFilter) return false;
    if (category && record.category !== category) return false;
    if (level && record.level !== level) return false;
    if (country && record.country.toLocaleLowerCase() !== country.toLocaleLowerCase()) return false;
    if (status && record.status !== status) return false;
    if (compensation && record.compensation_status !== compensation) return false;
    if (employmentType && record.employment_type !== employmentType) return false;
    if (workMode && record.work_mode !== workMode) return false;
    if (featured === 'true' && record.is_featured !== true) return false;
    if (featured === 'false' && record.is_featured !== false) return false;
    if (!search) return true;
    return [
      record.title,
      record.organization,
      record.description,
      record.country,
      record.location,
      record.experience_requirement,
    ].some((value) => value.toLocaleLowerCase().includes(search));
  });
}

function compareNullable(left: unknown, right: unknown) {
  if (left === null || left === undefined || left === '') {
    return right === null || right === undefined || right === '' ? 0 : 1;
  }
  if (right === null || right === undefined || right === '') return -1;
  const leftNumber = Number(left);
  const rightNumber = Number(right);
  if (Number.isFinite(leftNumber) && Number.isFinite(rightNumber)) {
    return leftNumber - rightNumber;
  }
  return String(left).localeCompare(String(right));
}

function sortOpportunities(records: OpportunityApiRecord[], ordering: string | null) {
  const requested = ordering || 'application_deadline,-created_at';
  const fields = requested.split(',').filter(Boolean);
  return [...records].sort((left, right) => {
    for (const field of fields) {
      const descending = field.startsWith('-');
      const key = descending ? field.slice(1) : field;
      if (!['application_deadline', 'created_at', 'compensation_amount', 'title'].includes(key)) {
        continue;
      }
      const comparison = compareNullable(left[key as keyof OpportunityApiRecord], right[key as keyof OpportunityApiRecord]);
      if (comparison) return descending ? -comparison : comparison;
    }
    return left.slug.localeCompare(right.slug);
  });
}

export function buildOpportunityFeed(
  requestUrl: string,
  djangoRecords: OpportunityApiRecord[],
  cataloguePrograms: ErasmusMundusProgram[],
  catalogueUrl: string,
  eaceaAvailable: boolean,
): OpportunityFeedResponse {
  const url = new URL(requestUrl);
  const catalogueRecords = filterCatalogueRecords(
    cataloguePrograms.map((program) => toCatalogueOpportunity(program, catalogueUrl)),
    url.searchParams,
  );
  const records = sortOpportunities(
    mergeOpportunitySources(djangoRecords, catalogueRecords),
    url.searchParams.get('ordering'),
  );
  const requestedPage = Number(url.searchParams.get('page') || 1);
  const page = Number.isSafeInteger(requestedPage) && requestedPage > 0
    ? requestedPage
    : 1;
  const pageSize = 20;
  const start = (page - 1) * pageSize;
  const results = records.slice(start, start + pageSize);
  const pageUrl = (pageNumber: number) => {
    const nextUrl = new URL(requestUrl);
    nextUrl.searchParams.set('page', String(pageNumber));
    return `${nextUrl.pathname}${nextUrl.search}`;
  };

  return {
    count: records.length,
    next: start + pageSize < records.length ? pageUrl(page + 1) : null,
    previous: page > 1 ? pageUrl(page - 1) : null,
    results,
    source_status: {
      django: 'available',
      eacea: eaceaAvailable ? 'available' : 'unavailable',
    },
  };
}
