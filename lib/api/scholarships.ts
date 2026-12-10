import { Scholarship } from '@/types';
import { api, PaginatedResponse, ScholarshipApiRecord } from './client';

const scholarshipTypeLabels: Record<string, Scholarship['type']> = {
  UNKNOWN: 'Unknown',
  FULL: 'Full',
  PARTIAL: 'Partial',
  MERIT: 'Merit-Based',
  NEED: 'Need-Based',
  RESEARCH: 'Research Grant',
  ATHLETIC: 'Athletic',
};

const scholarshipLevelLabels: Record<string, Scholarship['level']> = {
  UNKNOWN: 'Unknown',
  UNDERGRADUATE: 'Undergraduate',
  GRADUATE: 'Graduate',
  POSTGRADUATE: 'Postgraduate',
  DOCTORATE: 'PhD',
  POSTDOCTORAL: 'Postdoctoral',
  RESEARCH: 'Research',
  EXCHANGE: 'Exchange',
  SHORT_COURSE: 'Short Course',
  SUMMER_SCHOOL: 'Summer School',
  WINTER_SCHOOL: 'Winter School',
  FELLOWSHIP: 'Fellowship',
  ALL: 'All Levels',
};

export function mapScholarship(record: ScholarshipApiRecord): Scholarship {
  const type = scholarshipTypeLabels[record.type];
  if (!type) throw new Error(`Unsupported scholarship type: ${record.type}`);

  const level = scholarshipLevelLabels[record.level];
  if (!level) throw new Error(`Unsupported scholarship level: ${record.level}`);

  return {
    id: record.slug,
    title: record.name,
    provider: record.provider,
    country: record.country,
    amount: record.amount_type || record.amount || 'Not specified',
    type,
    eligibility: record.eligibility ?? [],
    deadline: record.application_deadline || '',
    description: record.description || record.short_description,
    level,
    fields: record.fields ?? [],
    applicationLink: record.application_url || record.website_url || '',
    featured: record.is_featured,
    fundingType: record.funding_type,
    providerType: record.provider_type,
    programType: record.program_type,
    tuitionCoveragePercent: record.tuition_coverage_percent,
    monthlyStipendAmount: record.monthly_stipend_amount,
    stipendCurrency: record.stipend_currency,
    accommodationProvided: record.accommodation_provided,
    travelSupport: record.travel_support,
    healthInsurance: record.health_insurance,
    applicationFee: record.application_fee,
    applicationFeeCurrency: record.application_fee_currency,
    requiredGpa: record.required_gpa,
    requiredSkills: record.required_skills,
    minimumWorkExperienceYears: record.minimum_work_experience_years,
    minimumAge: record.minimum_age,
    maximumAge: record.maximum_age,
    requiredEnglishTests: record.required_english_tests,
    englishScoreRequirements: record.english_score_requirements,
    applicationOpenDate: record.application_open_date,
    studyStartDate: record.study_start_date,
    duration: record.duration,
    nationalityEligibility: record.nationality_eligibility,
    eligibleNationalities: record.target_countries ?? [],
    excludedNationalities: record.excluded_countries ?? [],
    residenceEligibility: record.residence_eligibility,
    eligibleResidenceCountries: record.eligible_residence_countries ?? [],
    excludedResidenceCountries: record.excluded_residence_countries ?? [],
    documentsRequired: record.documents_required ?? [],
    verifiedSources: record.verified_sources ?? [],
  };
}

export async function getScholarships(): Promise<Scholarship[]> {
  const records: ScholarshipApiRecord[] = [];
  let page = 1;
  let response: PaginatedResponse<ScholarshipApiRecord>;

  do {
    response = await api.scholarships.list({ page });
    records.push(...response.results);
    page += 1;
  } while (response.next);

  return records.map(mapScholarship);
}

export async function getScholarshipPage(params: {
  page: number;
  search?: string;
  country?: string;
  provider?: string;
  nationality?: string;
  type?: string;
  level?: string;
  program_type?: string;
  provider_type?: string;
  funding_type?: string;
  field?: string;
  english_test?: string;
  no_english_test?: boolean;
  open_to_international?: boolean;
  closing_soon?: boolean;
  newly_added?: boolean;
  has_application_fee?: boolean;
  accommodation_provided?: boolean;
  travel_support?: boolean;
  health_insurance?: boolean;
  minimum_gpa_at_most?: number;
  minimum_stipend?: number;
  minimum_tuition_coverage?: number;
  eligible_age?: number;
  student_experience_years?: number;
  deadline_after?: string;
  deadline_before?: string;
  status?: string;
  ordering?: string;
}): Promise<{
  results: Scholarship[];
  count: number;
  next: string | null;
  previous: string | null;
}> {
  const response = await api.scholarships.list(params);
  return {
    ...response,
    results: response.results.map(mapScholarship),
  };
}

export async function getScholarship(slug: string): Promise<Scholarship> {
  const record = await api.scholarships.get(slug);
  return mapScholarship(record);
}
