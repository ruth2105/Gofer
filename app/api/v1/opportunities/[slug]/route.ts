import { NextResponse } from 'next/server';

import { erasmusCatalogueUrl, getErasmusMundusCatalogue } from '../../_lib/eacea-catalogue';

export async function GET(
  _request: Request,
  context: { params: Promise<{ slug: string }> },
) {
  try {
    const { slug } = await context.params;
    const programs = await getErasmusMundusCatalogue();
    const program = programs.find((item) => item.slug === slug);
    if (!program) {
      return NextResponse.json({ detail: 'Opportunity not found.' }, { status: 404 });
    }

    return NextResponse.json({
      ...program,
      short_description: (
        'Official Erasmus Mundus programme reference. Check the programme website for current '
        + 'funding, eligibility, and application details.'
      ),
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
        url: erasmusCatalogueUrl,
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
    }, {
      headers: { 'Cache-Control': 'public, s-maxage=3600, stale-while-revalidate=86400' },
    });
  } catch (error) {
    console.error('Unable to load the official EACEA opportunity detail.', error);
    return NextResponse.json(
      { detail: 'The official EACEA catalogue is temporarily unavailable. Please try again later.' },
      { status: 502 },
    );
  }
}
