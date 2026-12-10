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
      ...program,
      short_description: (
        'Official Erasmus Mundus programme reference. Check the programme website for current '
        + 'funding, eligibility, and application details.'
      ),
      organization: 'European Education and Culture Executive Agency (EACEA)',
      country: '',
      location: '',
      category: 'EXCHANGE' as const,
      listing_type: 'CATALOGUE_REFERENCE' as const,
      level: 'POSTGRADUATE' as const,
      eligibility: [],
      eligibility_scope: 'UNSPECIFIED' as const,
      eligible_nationalities: [],
      excluded_nationalities: [],
      eligibility_notes: 'Eligibility varies by programme; check its official website.',
      benefits: [],
      documents_required: [],
      required_skills: [],
      employment_type: 'UNKNOWN' as const,
      work_mode: 'UNKNOWN' as const,
      compensation_status: 'UNKNOWN' as const,
      compensation_amount: null,
      compensation_currency: '',
      compensation_period: '',
      duration: '',
      experience_requirement: '',
      minimum_experience_years: null,
      verified_sources: [{
        url: erasmusCatalogueUrl,
        organization: 'EACEA Erasmus Mundus catalogue',
        verified_at: program.updatedAt,
        verified_by: 'EACEA RSS feed',
      }],
      application_deadline: null,
      application_url: program.programUrl,
      official_website: program.catalogueUrl,
      status: 'NOT_CONFIRMED' as const,
      is_published: true,
      is_featured: false,
      created_at: program.updatedAt,
      updated_at: program.updatedAt,
    }));

    const category = url.searchParams.get('category');
    if (category && category !== 'EXCHANGE') records = [];
    if (query) {
      records = records.filter((record) =>
        `${record.title} ${record.organization} ${record.description}`.toLocaleLowerCase().includes(query));
    }
    const exactFilters: Array<[string, string]> = [
      ['country', ''],
      ['level', 'POSTGRADUATE'],
      ['funding', 'UNKNOWN'],
      ['employment_type', 'UNKNOWN'],
      ['work_mode', 'UNKNOWN'],
    ];
    if (exactFilters.some(([key, value]) => {
      const requested = url.searchParams.get(key);
      return requested !== null && requested !== value;
    })) {
      records = [];
    }
    if (url.searchParams.has('nationality')) records = [];
    const status = url.searchParams.get('status');
    if (status && status !== 'NOT_CONFIRMED') records = [];

    const ordering = url.searchParams.get('ordering');
    if (ordering === 'title' || ordering === '-title') {
      records.sort((a, b) => a.title.localeCompare(b.title) * (ordering === '-title' ? -1 : 1));
    }

    return NextResponse.json(paginate(request.url, records), {
      headers: { 'Cache-Control': 'public, s-maxage=3600, stale-while-revalidate=86400' },
    });
  } catch (error) {
    console.error('Unable to load the official EACEA opportunity catalogue.', error);
    return NextResponse.json(
      { detail: 'The official EACEA catalogue is temporarily unavailable. Please try again later.' },
      { status: 502 },
    );
  }
}
