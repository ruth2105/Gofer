import { NextResponse } from 'next/server';

import { erasmusCatalogueUrl, getErasmusMundusCatalogue } from '../../_lib/eacea-catalogue';

export async function GET(
  _request: Request,
  context: { params: Promise<{ slug: string }> },
) {
  try {
    const { slug } = await context.params;
    const program = (await getErasmusMundusCatalogue())
      .find((item) => item.slug === slug);
    if (!program) {
      return NextResponse.json({ detail: 'Scholarship programme not found.' }, { status: 404 });
    }

    return NextResponse.json({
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
    }, {
      headers: { 'Cache-Control': 'public, s-maxage=3600, stale-while-revalidate=86400' },
    });
  } catch (error) {
    console.error('Unable to load the official EACEA scholarship programme detail.', error);
    return NextResponse.json(
      { detail: 'The official EACEA catalogue is temporarily unavailable. Please try again later.' },
      { status: 502 },
    );
  }
}
