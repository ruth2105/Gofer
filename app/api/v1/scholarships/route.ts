import { connection, NextResponse } from 'next/server';

import { erasmusCatalogueUrl, getErasmusMundusCatalogue } from '../_lib/eacea-catalogue';

function paginate<T>(requestUrl: string, records: T[]) {
  const url = new URL(requestUrl);
  const requestedPage = Number.parseInt(url.searchParams.get('page') || '1', 10);
  const page = Number.isFinite(requestedPage) && requestedPage > 0 ? requestedPage : 1;
  const pageSize = 20;
  const start = (page - 1) * pageSize;
  const results = records.slice(start, start + pageSize);
  const makePageUrl = (pageNumber: number) => {
    const nextUrl = new URL(url);
    nextUrl.searchParams.set('page', String(pageNumber));
    return `${nextUrl.pathname}${nextUrl.search}`;
  };

  return {
    count: records.length,
    next: start + pageSize < records.length ? makePageUrl(page + 1) : null,
    previous: page > 1 ? makePageUrl(page - 1) : null,
    results,
  };
}

export async function GET(request: Request) {
  await connection();
  try {
    const url = new URL(request.url);
    const programs = await getErasmusMundusCatalogue();
    const query = (url.searchParams.get('search') || '').trim().toLocaleLowerCase();
    let records = programs.map((program) => ({
      id: program.id,
      slug: program.slug,
      name: program.title,
      short_description: (
        'Official Erasmus Mundus catalogue entry. Scholarship funding and application '
        + 'dates vary by programme; some listed programmes do not offer a scholarship.'
      ),
      description: program.description,
      provider: 'European Education and Culture Executive Agency (EACEA)',
      country: 'Multiple countries',
      type: 'UNKNOWN',
      level: 'POSTGRADUATE',
      program_type: 'ERASMUS_MUNDUS_PROGRAM_REFERENCE',
      provider_type: 'INTERNATIONAL_ORGANIZATION',
      funding_type: 'UNKNOWN',
      amount: null,
      amount_type: 'Funding availability varies by programme',
      tuition_coverage_percent: null,
      monthly_stipend_amount: null,
      stipend_currency: '',
      accommodation_provided: null,
      travel_support: null,
      health_insurance: null,
      application_fee: null,
      application_fee_currency: '',
      required_gpa: null,
      required_skills: [],
      minimum_work_experience_years: null,
      minimum_age: null,
      maximum_age: null,
      required_english_tests: null,
      english_score_requirements: null,
      application_open_date: null,
      application_deadline: null,
      study_start_date: null,
      duration: '',
      application_url: '',
      website_url: program.programUrl,
      status: 'NOT_CONFIRMED',
      is_featured: false,
      eligibility: [],
      fields: [],
      nationality_eligibility: 'NOT_CONFIRMED',
      residence_eligibility: 'NOT_CONFIRMED',
      target_countries: [],
      excluded_countries: [],
      eligible_residence_countries: [],
      excluded_residence_countries: [],
      documents_required: [],
      verified_sources: [{
        url: erasmusCatalogueUrl,
        organization: 'EACEA Erasmus Mundus catalogue',
        verified_at: program.updatedAt,
        verified_by: 'EACEA RSS feed',
      }],
      catalogue_url: erasmusCatalogueUrl,
      updated_at: program.updatedAt,
    }));

    if (query) {
      records = records.filter((record) =>
        `${record.name} ${record.provider} ${record.description}`.toLocaleLowerCase().includes(query));
    }
    const level = url.searchParams.get('level');
    if (level && level !== 'POSTGRADUATE') records = [];
    const programType = url.searchParams.get('program_type');
    if (programType && programType !== 'ERASMUS_MUNDUS_PROGRAM_REFERENCE') records = [];
    const supportedFilters = new Set(['page', 'search', 'ordering', 'level', 'program_type']);
    if ([...url.searchParams.keys()].some((key) => !supportedFilters.has(key))) {
      records = [];
    }

    const ordering = url.searchParams.get('ordering');
    if (ordering === 'name' || ordering === '-name') {
      records.sort((a, b) => a.name.localeCompare(b.name) * (ordering === '-name' ? -1 : 1));
    }

    return NextResponse.json(paginate(request.url, records), {
      headers: { 'Cache-Control': 'public, s-maxage=3600, stale-while-revalidate=86400' },
    });
  } catch (error) {
    console.error('Unable to load the official EACEA scholarship catalogue.', error);
    return NextResponse.json(
      { detail: 'The official EACEA catalogue is temporarily unavailable. Please try again later.' },
      { status: 502 },
    );
  }
}
