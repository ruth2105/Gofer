/**
 * API client for GOFER EXAM.
 * Browser sessions use HttpOnly JWT cookies and a CSRF token kept in memory.
 */

import axios from 'axios';
import type {
  AxiosError,
  AxiosInstance,
  InternalAxiosRequestConfig,
} from 'axios';

const API_BASE_URL = '/api/v1';

export interface VerifiedSourceApiRecord {
  url: string;
  organization: string;
  verified_at: string;
  verified_by: string;
}

export interface AdminOpportunitySourceRecordApiRecord {
  id: string;
  source: string;
  source_name: string;
  collection_run: string;
  opportunity: string | null;
  scholarship: string | null;
  source_title: string;
  record_kind: 'SCHOLARSHIP' | 'PROGRAM_REFERENCE' | 'OPPORTUNITY' | 'UNKNOWN';
  official_source_url: string;
  official_application_url: string;
  normalized_deadline: string | null;
  source_status: 'AVAILABLE' | 'UNAVAILABLE' | 'REMOVED' | 'INCOMPLETE';
  verification_status:
    | 'DISCOVERED'
    | 'NEEDS_REVIEW'
    | 'VERIFIED'
    | 'REJECTED'
    | 'EXPIRED'
    | 'SOURCE_UNAVAILABLE';
  verified_at: string | null;
  verified_by: string | null;
  verified_by_name: string | null;
  last_seen_at: string;
  last_changed_at: string | null;
}

export interface AdminOpportunitySourceApiRecord {
  id: string;
  name: string;
  organization: string;
  base_url: string;
  source_type: 'OFFICIAL_PROVIDER' | 'UNIVERSITY' | 'GOVERNMENT' | 'ORGANIZATION' | 'RSS' | 'API';
  collection_method: 'API' | 'RSS' | 'STRUCTURED_DATA' | 'PERMITTED_HTML';
  terms_url: string;
  robots_url: string;
  collection_config: Record<string, unknown>;
  is_active: boolean;
  collection_interval_hours: number;
  last_success_at: string | null;
  last_failure_at: string | null;
  last_error_code: string;
  last_error_message: string;
  reliability_status: 'UNKNOWN' | 'HEALTHY' | 'DEGRADED' | 'FAILING' | 'DISABLED';
  created_at: string;
  updated_at: string;
}

export interface AdminCollectionRunApiRecord {
  id: string;
  source: string;
  source_name: string;
  trigger_type: 'MANUAL' | 'SCHEDULED' | 'RETRY';
  status: 'RUNNING' | 'SUCCEEDED' | 'PARTIAL' | 'FAILED' | 'CANCELLED';
  started_at: string;
  finished_at: string | null;
  records_seen: number;
  records_created: number;
  records_updated: number;
  records_unchanged: number;
  records_flagged_duplicate: number;
  records_rejected: number;
  error_count: number;
  error_summary: Record<string, unknown>;
  collector_version: string;
}

export interface TelegramExtractedOpportunityData {
  title: string | null;
  category:
    | 'SCHOLARSHIP'
    | 'JOB'
    | 'INTERNSHIP'
    | 'FELLOWSHIP'
    | 'RESEARCH_GRANT'
    | 'GRANT'
    | 'TRAINING'
    | 'COMPETITION'
    | 'EXCHANGE_PROGRAM'
    | 'CONFERENCE'
    | 'VOLUNTEERING'
    | 'OTHER'
    | null;
  organization: string | null;
  country: string | null;
  audience: string | null;
  benefits: string | null;
  eligibility: string | null;
  application_deadline: string | null;
  application_url: string | null;
  description: string | null;
  required_documents: string[] | null;
}

export interface TelegramSubmissionEventApiRecord {
  id: number;
  action: string;
  actor: string | null;
  actor_name: string | null;
  actor_email: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface TelegramSubmissionApiRecord {
  id: string;
  channel_username: string;
  telegram_message_id: number;
  message_date: string | null;
  announcement_url: string;
  message_text: string;
  message_metadata: {
    attachments?: Array<{ type: string; file_name: string }>;
    forwarded_from?: {
      type?: string;
      channel_username?: string;
      message_id?: number;
    };
  };
  extracted_data: TelegramExtractedOpportunityData;
  missing_information: string[];
  verification_status:
    | 'VERIFIED'
    | 'NEEDS_REVIEW'
    | 'UNVERIFIED'
    | 'DUPLICATE'
    | 'EXPIRED'
    | 'SOURCE_UNAVAILABLE';
  verification_evidence: Array<{
    title?: string;
    url?: string;
    snippet?: string;
    registered_source_id?: string | null;
    registered_source_name?: string | null;
    official_domain_hint?: boolean;
    field_comparisons?: Record<string, string>;
    type?: string;
    verified_by?: string;
    verified_at?: string;
  }>;
  official_source_url: string;
  official_application_url: string;
  duplicate_opportunity: string | null;
  duplicate_scholarship: string | null;
  duplicate_opportunity_title: string | null;
  duplicate_scholarship_title: string | null;
  opportunity: string | null;
  opportunity_title: string | null;
  scholarship: string | null;
  scholarship_title: string | null;
  processing_status: 'PENDING' | 'RUNNING' | 'SUCCEEDED' | 'FAILED';
  processing_started_at: string | null;
  processed_at: string | null;
  last_processing_error: string;
  reviewed_by: string | null;
  reviewed_at: string | null;
  approved_by: string | null;
  approved_at: string | null;
  status: 'PENDING' | 'REVIEWED' | 'APPROVED' | 'PUBLISHED' | 'REJECTED' | 'DISMISSED';
  created_at: string;
  updated_at: string;
  events: TelegramSubmissionEventApiRecord[];
}

export interface AdminServiceApiRecord extends ServiceApiRecord {
  consultant: string | null;
  is_active: boolean;
  view_count: number;
  purchase_count: number;
  created_at: string;
  updated_at: string;
}

export interface AdminConsultationApiRecord {
  id: string;
  student: string;
  student_name: string;
  student_email: string;
  consultant: string;
  consultant_name: string;
  consultant_email: string;
  service: string | null;
  service_title: string;
  type: 'VIDEO' | 'PHONE' | 'IN_PERSON' | 'CHAT';
  title: string;
  description: string;
  scheduled_date: string;
  scheduled_time: string;
  duration_minutes: number;
  timezone: string;
  status: 'PENDING' | 'CONFIRMED' | 'COMPLETED' | 'CANCELLED' | 'NO_SHOW';
  is_paid: boolean;
  payment_amount: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface ScholarshipApiRecord {
  id: string;
  slug: string;
  name: string;
  short_description: string;
  description?: string;
  provider: string;
  country: string;
  type: string;
  level: string;
  program_type: string;
  provider_type: string;
  funding_type: string;
  amount: string | null;
  amount_type: string;
  tuition_coverage_percent: string | null;
  monthly_stipend_amount: string | null;
  stipend_currency: string;
  accommodation_provided: boolean | null;
  travel_support: boolean | null;
  health_insurance: boolean | null;
  application_fee: string | null;
  application_fee_currency: string;
  required_gpa: string | null;
  required_skills: string[] | null;
  minimum_work_experience_years: number | null;
  minimum_age: number | null;
  maximum_age: number | null;
  required_english_tests: string[] | null;
  english_score_requirements: Record<string, string> | null;
  application_open_date: string | null;
  application_deadline: string | null;
  study_start_date: string | null;
  duration: string;
  application_url?: string;
  website_url?: string;
  status: 'UNKNOWN' | 'OPEN' | 'UPCOMING' | 'CLOSED' | 'EXPIRED' | 'ARCHIVED';
  is_featured: boolean;
  is_published?: boolean;
  published_at?: string | null;
  view_count?: number;
  application_count?: number;
  success_rate?: string;
  contact_email?: string;
  eligibility?: string[] | null;
  fields?: string[] | null;
  nationality_eligibility?: 'ALL' | 'SPECIFIC' | 'NOT_CONFIRMED';
  residence_eligibility?: 'ALL' | 'SPECIFIC' | 'NOT_CONFIRMED';
  target_countries?: string[];
  excluded_countries?: string[];
  eligible_residence_countries?: string[];
  excluded_residence_countries?: string[];
  documents_required?: string[];
  verified_sources?: VerifiedSourceApiRecord[];
  source_records?: AdminOpportunitySourceRecordApiRecord[];
}

export interface ScholarshipSourcePreviewRecord {
  id: string;
  title: string;
  source_name: string;
  organization: string;
  record_kind: 'SCHOLARSHIP' | 'PROGRAM_REFERENCE' | 'UNKNOWN';
  verification_status: 'DISCOVERED' | 'NEEDS_REVIEW';
  deadline: string | null;
}

interface ScholarshipSourcePreviewResponse {
  count: number;
  results: ScholarshipSourcePreviewRecord[];
}

export interface UniversityApiRecord {
  id: string;
  slug: string;
  name: string;
  country: string;
  city: string;
  type: string;
  description?: string;
  world_ranking: number | null;
  total_students: number;
  international_students: number;
  international_student_percentage: number;
  tuition_fee: string | null;
  national_ranking?: number | null;
  founded_year?: number | null;
  acceptance_rate?: string | null;
  application_fee?: string;
  minimum_gpa?: string | null;
  is_featured: boolean;
  is_partner: boolean;
  website_url?: string;
  programs?: string[];
  popular_majors?: string[];
  required_tests?: string[];
  address?: string;
  image?: string | null;
  logo?: string | null;
  is_active?: boolean;
  admissions_email?: string;
  phone_number?: string;
}

export interface DestinationApiRecord {
  id: string;
  slug: string;
  name: string;
  flag_emoji: string;
  description: string;
  total_universities: number;
  international_students: number;
  is_popular: boolean;
  is_featured: boolean;
  average_tuition_fee: string;
  average_living_cost: string;
  primary_language: string;
  highlights?: string[];
  work_while_studying?: boolean;
  work_hours_per_week?: number;
  post_study_work_visa?: boolean;
  post_study_work_duration?: string;
  english_required?: boolean;
  required_tests?: string[];
  scholarship_availability?: string;
  visa_processing_time?: string;
  official_education_website?: string;
  embassy_website?: string;
  is_active?: boolean;
}

export interface ServiceApiRecord {
  id: string;
  slug: string;
  title: string;
  description: string;
  short_description: string;
  category: string;
  price: string;
  currency: string;
  duration: string;
  features: string[];
  is_featured: boolean;
  image: string | null;
}

export interface OpportunityApiRecord {
  id: string;
  title: string;
  slug: string;
  short_description: string;
  description: string;
  organization: string;
  country: string;
  location: string;
  category: 'JOB' | 'INTERNSHIP' | 'FELLOWSHIP' | 'EXCHANGE' | 'TRAINING' | 'RESEARCH' | 'CONFERENCE' | 'VOLUNTEERING' | 'COMPETITION' | 'GRANT' | 'OTHER';
  listing_type?: 'CATALOGUE_REFERENCE' | 'OPPORTUNITY';
  level: 'UNKNOWN' | 'HIGH_SCHOOL' | 'UNDERGRADUATE' | 'GRADUATE' | 'POSTGRADUATE' | 'DOCTORATE' | 'ALL_LEVELS';
  eligibility: string[];
  eligibility_scope?: 'UNSPECIFIED' | 'ETHIOPIA_ONLY' | 'ETHIOPIA_AND_OTHERS' | 'OTHER_NATIONALITIES';
  eligible_nationalities?: string[];
  excluded_nationalities?: string[];
  eligibility_notes?: string;
  benefits: string[];
  documents_required?: string[];
  required_skills: string[];
  employment_type: 'UNKNOWN' | 'FULL_TIME' | 'PART_TIME' | 'CONTRACT' | 'TEMPORARY' | 'OTHER';
  work_mode: 'UNKNOWN' | 'ON_SITE' | 'HYBRID' | 'REMOTE';
  compensation_status: 'UNKNOWN' | 'PAID' | 'UNPAID';
  compensation_amount: string | null;
  compensation_currency: string;
  compensation_period: 'HOURLY' | 'MONTHLY' | 'ANNUAL' | 'PROJECT' | 'OTHER' | '';
  duration: string;
  experience_requirement: string;
  minimum_experience_years: number | null;
  verified_sources: VerifiedSourceApiRecord[];
  source_records?: AdminOpportunitySourceRecordApiRecord[];
  application_deadline: string | null;
  application_url: string;
  official_website: string;
  status: 'UPCOMING' | 'OPEN' | 'CLOSED' | 'EXPIRED' | 'ARCHIVED' | 'NOT_CONFIRMED';
  is_published: boolean;
  is_featured: boolean;
  created_at: string;
  updated_at: string;
}

export interface OpportunityFeedApiResponse extends PaginatedResponse<OpportunityApiRecord> {
  source_status?: {
    django: 'available';
    eacea: 'available' | 'unavailable';
  };
}

export interface OpportunityMatchApiRecord {
  status: 'ELIGIBLE' | 'NOT_ELIGIBLE' | 'NEEDS_VERIFICATION';
  match_percentage: number;
  match_confidence: number;
  reasons: string[];
  needs_verification: string[];
}

export interface PersonalizedOpportunityResult {
  opportunity: OpportunityApiRecord;
  match: OpportunityMatchApiRecord;
}

export interface CountryApiRecord {
  code: string;
  name: string;
  official_name: string;
  alpha3_code: string;
  flag_emoji: string;
  region: string;
  subregion: string;
}

export interface StudentProfileApiRecord {
  id: string;
  date_of_birth: string | null;
  gender: string;
  nationality: string;
  nationality_country: string | null;
  passport_number: string;
  address: string;
  city: string;
  country: string;
  residence_country: string | null;
  postal_code: string;
  emergency_contact_name: string;
  emergency_contact_phone: string;
  emergency_contact_relationship: string;
  current_education_level: 'HIGH_SCHOOL' | 'UNDERGRADUATE' | 'GRADUATE' | 'POSTGRADUATE';
  school_name: string;
  field_of_study: string;
  graduation_year: number | null;
  gpa: string | null;
  target_countries: string[];
  target_degree_level: string;
  preferred_fields: string[];
  budget_range: string;
  funding_preferences: string[];
  english_test_type: string;
  english_test_score: string;
  gre_score: number | null;
  gmat_score: number | null;
  sat_score: number | null;
  profile_completed: boolean;
}

export interface EducationApiRecord {
  id: string;
  institution_name: string;
  degree_level: 'HIGH_SCHOOL' | 'ASSOCIATE' | 'BACHELOR' | 'MASTER' | 'DOCTORATE' | 'DIPLOMA' | 'CERTIFICATE';
  field_of_study: string;
  country: string | null;
  country_name?: string | null;
  start_date: string;
  end_date: string | null;
  is_current: boolean;
  gpa: string | number | null;
  gpa_scale: string | number;
  achievements: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface WorkExperienceApiRecord {
  id: string;
  company_name: string;
  position_title: string;
  employment_type: 'FULL_TIME' | 'PART_TIME' | 'INTERNSHIP' | 'CONTRACT' | 'FREELANCE' | 'VOLUNTEER';
  location: string;
  country: string | null;
  country_name?: string | null;
  start_date: string;
  end_date: string | null;
  is_current: boolean;
  description: string;
  skills_used: string[];
  created_at: string;
  updated_at: string;
}

export interface SkillApiRecord {
  id: string;
  name: string;
  category: 'TECHNICAL' | 'LANGUAGE' | 'SOFT_SKILL' | 'ACADEMIC' | 'OTHER';
  proficiency: 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED' | 'EXPERT';
  years_of_experience: number | null;
  created_at: string;
  updated_at: string;
}

export interface StudentProfileDetailApiRecord extends StudentProfileApiRecord {
  education_history: EducationApiRecord[];
  work_experience: WorkExperienceApiRecord[];
  skills: SkillApiRecord[];
}

export interface DocumentApiRecord {
  id: string;
  user?: string;
  owner_email?: string;
  owner_name?: string;
  document_type: 'PASSPORT' | 'TRANSCRIPT' | 'DIPLOMA' | 'RECOMMENDATION' | 'PERSONAL_STATEMENT' | 'CV' | 'FINANCIAL' | 'TEST_SCORE' | 'PHOTO' | 'OTHER';
  title: string;
  description: string;
  file: string;
  file_size: number;
  file_size_mb: number;
  file_extension: string;
  application?: string | null;
  consultation?: string | null;
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'EXPIRED';
  verified_by?: string | null;
  verified_by_name?: string | null;
  verification_notes?: string | null;
  verified_at?: string | null;
  expiry_date?: string | null;
  is_expired: boolean;
  is_confidential: boolean;
  created_at: string;
  updated_at: string;
}

export interface DocumentListApiRecord {
  id: string;
  owner_name: string;
  document_type: DocumentApiRecord['document_type'];
  title: string;
  file_size_mb: number;
  file_extension: string;
  status: DocumentApiRecord['status'];
  expiry_date: string | null;
  is_expired: boolean;
  is_confidential: boolean;
  created_at: string;
  updated_at: string;
}

export interface StudentProfileCompletionApiRecord {
  percentage: number;
  is_completed: boolean;
  missing_fields: string[];
}

export interface ConsultantDirectoryApiRecord {
  consultant_id: string;
  name: string;
  company_name: string;
  job_title: string;
  years_of_experience: number;
  bio: string;
  specializations: string[];
  languages: string[];
  expertise_countries: string[];
  expertise_fields: string[];
  consultation_rate: string;
  availability_hours: string;
  timezone: string;
}

export interface ConsultationApiRecord {
  id: string;
  consultant?: string;
  consultant_name?: string;
  student_name?: string;
  student_email?: string;
  service?: string | null;
  service_title?: string;
  type: 'VIDEO' | 'PHONE' | 'IN_PERSON' | 'CHAT';
  title: string;
  description: string;
  scheduled_date: string;
  scheduled_time: string;
  duration_minutes: number;
  timezone: string;
  meeting_url: string;
  meeting_id: string;
  meeting_password: string;
  status: 'PENDING' | 'CONFIRMED' | 'COMPLETED' | 'CANCELLED' | 'NO_SHOW';
  student_notes?: string;
  consultant_notes?: string;
  action_items?: string[];
  student_rating?: number | null;
  student_feedback?: string;
  created_at: string;
  updated_at: string;
}

export interface NotificationApiRecord {
  id: string;
  type: string;
  priority: 'LOW' | 'NORMAL' | 'HIGH' | 'URGENT';
  title: string;
  message: string;
  action_url: string;
  action_text: string;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface UserApiRecord {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone_number: string;
  role: 'STUDENT' | 'CONSULTANT' | 'ADMIN' | 'SUPERADMIN';
  is_verified: boolean;
  phone_verified: boolean;
  is_active?: boolean;
  consultant_verification_status?: 'PENDING' | 'VERIFIED' | 'REJECTED' | 'NOT_APPLICABLE';
  date_joined: string;
}

export interface ConsultantProfileApiRecord {
  company_name: string;
  job_title: string;
  years_of_experience: number;
  bio: string;
  specializations: string[];
  languages: string[];
  expertise_countries: string[];
  expertise_fields: string[];
  consultation_rate: string;
  availability_hours: string;
  timezone: string;
  verification_status: 'PENDING' | 'VERIFIED' | 'REJECTED';
  is_available: boolean;
  is_featured: boolean;
  total_consultations: number;
  total_students_helped: number;
  average_rating: string;
  success_rate: string;
  verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ApplicationApiRecord {
  id: string;
  application_type: 'UNIVERSITY' | 'SCHOLARSHIP';
  university: string | null;
  university_name: string | null;
  program_name: string;
  degree_level: string;
  scholarship: string | null;
  scholarship_name: string | null;
  status: 'DRAFT' | 'SUBMITTED' | 'UNDER_REVIEW' | 'ACCEPTED' | 'REJECTED' | 'WAITLISTED' | 'WITHDRAWN';
  submission_date: string | null;
  deadline_date: string | null;
  decision_date: string | null;
  application_id: string;
  application_url: string;
  notes: string;
  status_updates: Array<{
    status: string;
    note: string;
    timestamp: string;
  }>;
  created_at: string;
  updated_at: string;
}

export interface SavedOpportunityApiRecord {
  id: string;
  opportunity: string;
  opportunity_details: OpportunityApiRecord;
  status: 'SAVED' | 'PLANNING' | 'APPLIED';
  notes: string;
  applied_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConsultantApplicationApiRecord {
  id: string;
  student_name: string;
  student_email: string;
  application_type: 'UNIVERSITY' | 'SCHOLARSHIP';
  target_name: string;
  program_name: string;
  degree_level: string;
  status: ApplicationApiRecord['status'];
  deadline_date: string | null;
  submission_date: string | null;
  updated_at: string;
}

export interface AdminApplicationApiRecord extends ApplicationApiRecord {
  student: string;
  student_name: string;
  student_email: string;
  consultant: string | null;
  consultant_name: string | null;
  consultant_email: string | null;
  admin_notes: string;
}

export interface AdminOverviewApiRecord {
  users: {
    registered?: number;
    students: number;
    consultants: number;
    administrators: number;
    active_students?: number;
    active_consultants?: number;
    verified_students?: number;
  };
  catalogues: {
    published_scholarships: number;
    universities: number;
    destinations: number;
    active_services: number;
  };
  opportunities: {
    total?: number;
    published: number;
    pending_review: number;
    active_sources: number;
    categories?: Array<{ category: string; count: number }>;
    sources?: Array<{
      id: string;
      name: string;
      is_active: boolean;
      reliability_status: string;
      record_count: number;
      verified_record_count: number;
      run_count: number;
      last_success_at: string | null;
      last_failure_at: string | null;
    }>;
  };
  applications: {
    total: number;
    by_status: Partial<Record<ApplicationApiRecord['status'], number>>;
  };
  consultations: {
    total: number;
    by_status: Record<string, number>;
  };
  saved_opportunities?: {
    total: number;
    by_status: Record<string, number>;
  };
  collections?: {
    total: number;
    by_status: Record<string, number>;
    success_rate: number;
    failed: number;
    partial: number;
  };
}

export interface AdminReportApiRecord extends AdminOverviewApiRecord {
  as_of: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface SecurityAuditEventApiRecord {
  id: number;
  action: string;
  actor_id: string | null;
  actor_email: string | null;
  actor_role: string;
  target_id: string | null;
  target_email: string | null;
  target_role: string;
  object_type: string;
  object_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
  withCredentials: true,
});

let csrfToken: string | null = null;
let currentUser: UserApiRecord | null = null;
let currentUserRequest: Promise<UserApiRecord> | null = null;

async function getCsrfToken(): Promise<string> {
  if (!csrfToken) {
    const response = await axios.get<{ csrfToken: string }>(
      `${API_BASE_URL}/auth/csrf/`,
      { withCredentials: true, timeout: 30000 }
    );
    csrfToken = response.data.csrfToken;
  }
  return csrfToken;
}

export const clearAuth = (): void => {
  currentUser = null;
  csrfToken = null;
  currentUserRequest = null;
};

function getCurrentUser(): Promise<UserApiRecord> {
  if (currentUserRequest) return currentUserRequest;

  const request = apiClient.get<UserApiRecord>('/auth/me/').then(({ data }) => {
    currentUser = data;
    return data;
  });
  const trackedRequest = request.finally(() => {
    if (currentUserRequest === trackedRequest) currentUserRequest = null;
  });
  currentUserRequest = trackedRequest;
  return trackedRequest;
}

function notifyAuthChanged(): void {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event('gofer:auth-changed'));
  }
}

apiClient.interceptors.request.use(
  async (config: InternalAxiosRequestConfig) => {
    const method = config.method?.toUpperCase();
    if (method && !['GET', 'HEAD', 'OPTIONS', 'TRACE'].includes(method)) {
      config.headers.set('X-CSRFToken', await getCsrfToken());
    }
    return config;
  },
  (error: AxiosError) => Promise.reject(error)
);

let isRefreshing = false;
let failedQueue: Array<{
  resolve: () => void;
  reject: (reason: unknown) => void;
}> = [];

function processQueue(error: unknown = null): void {
  failedQueue.forEach((request) => {
    if (error) request.reject(error);
    else request.resolve();
  });
  failedQueue = [];
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as
      | (InternalAxiosRequestConfig & { _retry?: boolean })
      | undefined;
    const url = originalRequest?.url ?? '';
    const isSessionRequest = [
      '/auth/csrf/',
      '/auth/login/',
      '/auth/register/',
      '/auth/logout/',
      '/auth/token/refresh/',
    ].some((path) => url.includes(path));

    if (
      error.response?.status !== 401
      || !originalRequest
      || originalRequest._retry
      || isSessionRequest
    ) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;
    if (isRefreshing) {
      return new Promise<void>((resolve, reject) => {
        failedQueue.push({ resolve, reject });
      }).then(() => apiClient(originalRequest));
    }

    isRefreshing = true;
    try {
      await api.auth.refreshToken();
      processQueue();
      return await apiClient(originalRequest);
    } catch (refreshError) {
      processQueue(refreshError);
      clearAuth();
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new Event('gofer:session-expired'));
      }
      return Promise.reject(refreshError);
    } finally {
      isRefreshing = false;
    }
  }
);

export const api = {
  auth: {
    register: async (data: {
      email: string;
      password: string;
      password2: string;
      first_name: string;
      last_name: string;
      phone_number?: string;
    }) => {
      const response = await apiClient.post<{
        user: UserApiRecord;
        email: string;
        message: string;
        resend_cooldown_seconds: number;
      }>('/auth/register/', data);
      return response.data;
    },

    verifyEmail: async (token: string) => {
      const response = await apiClient.post<{
        status: 'verified' | 'already_verified';
        message: string;
      }>('/auth/verify-email/', { token });
      return response.data;
    },

    resendVerificationEmail: async (email: string) => {
      const response = await apiClient.post<{ message: string; cooldown_seconds: number }>(
        '/auth/resend-verification/',
        { email }
      );
      return response.data;
    },

    sendPhoneVerificationCode: async (phone_number: string) => {
      const response = await apiClient.post<{
        status: 'accepted' | 'already_verified';
        message?: string;
        phone_number: string;
        phone_verified: boolean;
        expires_at?: string;
        resend_cooldown_seconds?: number;
      }>('/auth/phone/send-otp/', { phone_number });
      if (currentUser) {
        currentUser = {
          ...currentUser,
          phone_number: response.data.phone_number,
          phone_verified: response.data.phone_verified,
        };
      }
      return response.data;
    },

    verifyPhoneVerificationCode: async (code: string) => {
      const response = await apiClient.post<{
        status: 'verified' | 'already_verified';
        phone_verified: boolean;
        message: string;
      }>('/auth/phone/verify-otp/', { code });
      if (currentUser) {
        currentUser = {
          ...currentUser,
          phone_verified: response.data.phone_verified,
        };
      }
      return response.data;
    },

    requestPasswordReset: async (email: string) => {
      const response = await apiClient.post<{ message: string }>(
        '/auth/password/reset/',
        { email }
      );
      return response.data;
    },

    confirmPasswordReset: async (data: {
      uid: string;
      token: string;
      new_password: string;
      new_password2: string;
    }) => {
      const response = await apiClient.post<{ message: string }>(
        '/auth/password/reset/confirm/',
        data
      );
      return response.data;
    },

    changePassword: async (data: {
      old_password: string;
      new_password: string;
      new_password2: string;
    }) => {
      const response = await apiClient.post<{ message: string }>(
        '/auth/password/change/',
        data
      );
      clearAuth();
      notifyAuthChanged();
      return response.data;
    },

    login: async (data: { email: string; password: string }) => {
      const response = await apiClient.post<{
        user: UserApiRecord;
        message: string;
      }>('/auth/login/', data);
      currentUser = response.data.user;
      notifyAuthChanged();
      return response.data;
    },

    logout: async () => {
      try {
        await apiClient.post('/auth/logout/', {});
      } finally {
        clearAuth();
        notifyAuthChanged();
      }
    },

    refreshToken: async () => {
      const response = await apiClient.post<{ message: string }>(
        '/auth/token/refresh/',
        {}
      );
      return response.data;
    },

    getCurrentUser,

    updateProfile: async (data: {
      first_name?: string;
      last_name?: string;
      phone_number?: string;
    }) => {
      const response = await apiClient.patch<UserApiRecord>('/auth/me/', data);
      currentUser = response.data;
      return response.data;
    },
  },

  applications: {
    list: async (params?: { page?: number }) => {
      const response = await apiClient.get<PaginatedResponse<ApplicationApiRecord>>(
        '/applications/',
        { params }
      );
      return response.data;
    },

    create: async (data: {
      application_type: 'UNIVERSITY' | 'SCHOLARSHIP';
      university?: string | null;
      scholarship?: string | null;
      program_name?: string;
      degree_level?: string;
      deadline_date?: string | null;
      application_id?: string;
      application_url?: string;
      notes?: string;
    }) => {
      const response = await apiClient.post<ApplicationApiRecord>('/applications/', data);
      return response.data;
    },

    submit: async (id: string) => {
      const response = await apiClient.post<ApplicationApiRecord>(
        `/applications/${id}/submit/`,
        {}
      );
      return response.data;
    },

    withdraw: async (id: string) => {
      const response = await apiClient.post<ApplicationApiRecord>(
        `/applications/${id}/withdraw/`,
        {}
      );
      return response.data;
    },

    savedOpportunities: {
      list: async (params?: { page?: number }) => {
        const response = await apiClient.get<PaginatedResponse<SavedOpportunityApiRecord>>(
          '/applications/saved-opportunities/',
          { params }
        );
        return response.data;
      },

      create: async (opportunity: string) => {
        const response = await apiClient.post<SavedOpportunityApiRecord>(
          '/applications/saved-opportunities/',
          { opportunity }
        );
        return response.data;
      },

      update: async (
        id: string,
        data: Partial<Pick<SavedOpportunityApiRecord, 'status' | 'notes'>>
      ) => {
        const response = await apiClient.patch<SavedOpportunityApiRecord>(
          `/applications/saved-opportunities/${id}/`,
          data
        );
        return response.data;
      },

      remove: async (id: string) => {
        await apiClient.delete(`/applications/saved-opportunities/${id}/`);
      },
    },
  },

  consultations: {
    consultants: async () => {
      const response = await apiClient.get<ConsultantDirectoryApiRecord[]>(
        '/consultations/consultants/'
      );
      return response.data;
    },
    list: async (params?: { page?: number }) => {
      const response = await apiClient.get<PaginatedResponse<ConsultationApiRecord>>(
        '/consultations/',
        { params }
      );
      return response.data;
    },
    create: async (data: {
      consultant: string;
      type: ConsultationApiRecord['type'];
      title: string;
      description?: string;
      scheduled_date: string;
      scheduled_time: string;
      duration_minutes: number;
      timezone: string;
      student_notes?: string;
    }) => {
      const response = await apiClient.post<ConsultationApiRecord>('/consultations/', data);
      return response.data;
    },
    cancel: async (id: string) => {
      const response = await apiClient.post<ConsultationApiRecord>(
        `/consultations/${id}/cancel/`,
        {}
      );
      return response.data;
    },
    feedback: async (id: string, rating: number, feedback: string) => {
      const response = await apiClient.post<ConsultationApiRecord>(
        `/consultations/${id}/feedback/`,
        { rating, feedback }
      );
      return response.data;
    },
    assigned: async (params?: {
      page?: number;
      search?: string;
      status?: ConsultationApiRecord['status'] | '';
    }) => {
      const response = await apiClient.get<PaginatedResponse<ConsultationApiRecord>>(
        '/consultations/consultant/assigned/',
        { params }
      );
      return response.data;
    },
    consultantAction: async (
      id: string,
      action: 'confirm' | 'cancel' | 'complete',
      data: { meeting_url?: string; consultant_notes?: string; action_items?: string[] } = {}
    ) => {
      const response = await apiClient.post<ConsultationApiRecord>(
        `/consultations/consultant/assigned/${id}/${action}/`,
        data
      );
      return response.data;
    },
  },

  notifications: {
    list: async (params?: { page?: number; unread?: boolean }) => {
      const response = await apiClient.get<PaginatedResponse<NotificationApiRecord>>(
        '/notifications/',
        { params }
      );
      return response.data;
    },
    unreadCount: async () => {
      const response = await apiClient.get<{ count: number }>('/notifications/unread-count/');
      return response.data.count;
    },
    markRead: async (id: string) => {
      const response = await apiClient.post<NotificationApiRecord>(
        `/notifications/${id}/read/`,
        {}
      );
      return response.data;
    },
    markAllRead: async () => {
      const response = await apiClient.post<{ updated_count: number }>(
        '/notifications/read-all/',
        {}
      );
      return response.data.updated_count;
    },
  },

  students: {
    profile: async () => {
      const response = await apiClient.get<StudentProfileApiRecord>('/students/me/');
      return response.data;
    },
    detail: async () => {
      const response = await apiClient.get<StudentProfileDetailApiRecord>('/students/me/detail/');
      return response.data;
    },
    updateProfile: async (
      data: Partial<Omit<StudentProfileApiRecord, 'id' | 'profile_completed'>>
    ) => {
      const response = await apiClient.patch<StudentProfileApiRecord>('/students/me/', data);
      return response.data;
    },
    profileCompletion: async () => {
      const response = await apiClient.get<StudentProfileCompletionApiRecord>(
        '/students/me/completion/'
      );
      return response.data;
    },
    education: {
      list: async () => {
        const response = await apiClient.get<EducationApiRecord[]>('/students/education/');
        return response.data;
      },
      create: async (data: Omit<EducationApiRecord, 'id' | 'country_name' | 'created_at' | 'updated_at'>) => {
        const response = await apiClient.post<EducationApiRecord>('/students/education/', data);
        return response.data;
      },
      update: async (id: string, data: Partial<Omit<EducationApiRecord, 'id' | 'country_name' | 'created_at' | 'updated_at'>>) => {
        const response = await apiClient.patch<EducationApiRecord>(`/students/education/${id}/`, data);
        return response.data;
      },
      delete: async (id: string) => {
        const response = await apiClient.delete(`/students/education/${id}/`);
        return response.data;
      },
    },
    experience: {
      list: async () => {
        const response = await apiClient.get<WorkExperienceApiRecord[]>('/students/experience/');
        return response.data;
      },
      create: async (data: Omit<WorkExperienceApiRecord, 'id' | 'country_name' | 'created_at' | 'updated_at'>) => {
        const response = await apiClient.post<WorkExperienceApiRecord>('/students/experience/', data);
        return response.data;
      },
      update: async (id: string, data: Partial<Omit<WorkExperienceApiRecord, 'id' | 'country_name' | 'created_at' | 'updated_at'>>) => {
        const response = await apiClient.patch<WorkExperienceApiRecord>(`/students/experience/${id}/`, data);
        return response.data;
      },
      delete: async (id: string) => {
        const response = await apiClient.delete(`/students/experience/${id}/`);
        return response.data;
      },
    },
    skills: {
      list: async () => {
        const response = await apiClient.get<SkillApiRecord[]>('/students/skills/');
        return response.data;
      },
      create: async (data: { name: string; category?: SkillApiRecord['category']; proficiency?: SkillApiRecord['proficiency']; years_of_experience?: number | null; }) => {
        const response = await apiClient.post<SkillApiRecord>('/students/skills/', data);
        return response.data;
      },
      update: async (id: string, data: Partial<Pick<SkillApiRecord, 'name' | 'category' | 'proficiency' | 'years_of_experience'>>) => {
        const response = await apiClient.patch<SkillApiRecord>(`/students/skills/${id}/`, data);
        return response.data;
      },
      delete: async (id: string) => {
        const response = await apiClient.delete(`/students/skills/${id}/`);
        return response.data;
      },
    },
  },

  documents: {
    list: async () => {
      const response = await apiClient.get<PaginatedResponse<DocumentApiRecord>>('/documents/');
      return response.data.results;
    },
    create: async (data: FormData, onUploadProgress?: (progressEvent: { loaded: number; total?: number | null }) => void) => {
      const response = await apiClient.post<DocumentApiRecord>('/documents/', data, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (progressEvent) => {
          onUploadProgress?.(progressEvent);
        },
      });
      return response.data;
    },
    update: async (id: string, data: Partial<Pick<DocumentApiRecord, 'title' | 'description' | 'document_type' | 'expiry_date' | 'is_confidential'>>) => {
      const response = await apiClient.patch<DocumentApiRecord>(`/documents/${id}/`, data);
      return response.data;
    },
    delete: async (id: string) => {
      const response = await apiClient.delete(`/documents/${id}/`);
      return response.data;
    },
    download: async (id: string) => {
      const response = await apiClient.get<Blob>(`/documents/${id}/download/`, {
        responseType: 'blob',
      });
      return response.data;
    },
    byApplication: async (applicationId: string) => {
      const response = await apiClient.get<DocumentListApiRecord[]>(
        '/documents/by_application/',
        { params: { application_id: applicationId } }
      );
      return response.data;
    },
  },

  consultant: {
    profile: async () => {
      const response = await apiClient.get<ConsultantProfileApiRecord>(
        '/consultations/me/'
      );
      return response.data;
    },
    updateProfile: async (data: Partial<Pick<
      ConsultantProfileApiRecord,
      | 'company_name'
      | 'job_title'
      | 'years_of_experience'
      | 'bio'
      | 'specializations'
      | 'languages'
      | 'expertise_countries'
      | 'expertise_fields'
      | 'consultation_rate'
      | 'availability_hours'
      | 'timezone'
      | 'is_available'
    >>) => {
      const response = await apiClient.patch<ConsultantProfileApiRecord>(
        '/consultations/me/',
        data
      );
      return response.data;
    },
    assignedApplications: async (params?: {
      page?: number;
      search?: string;
      status?: ConsultantApplicationApiRecord['status'] | '';
    }) => {
      const response = await apiClient.get<PaginatedResponse<ConsultantApplicationApiRecord>>(
        '/applications/consultant/assigned/',
        { params }
      );
      return response.data;
    },
    startApplicationReview: async (applicationId: string, note: string) => {
      const response = await apiClient.post<ConsultantApplicationApiRecord>(
        `/applications/consultant/assigned/${applicationId}/start-review/`,
        { note }
      );
      return response.data;
    },
  },

  admin: {
    overview: async () => {
      const response = await apiClient.get<AdminOverviewApiRecord>(
        '/applications/admin/overview/'
      );
      return response.data;
    },
    applications: async (params?: {
      page?: number;
      search?: string;
      status?: ApplicationApiRecord['status'];
      application_type?: ApplicationApiRecord['application_type'];
      consultant?: string;
      ordering?: string;
    }) => {
      const response = await apiClient.get<PaginatedResponse<AdminApplicationApiRecord>>(
        '/applications/admin/applications/',
        { params }
      );
      return response.data;
    },
    updateApplication: async (
      applicationId: string,
      data: Partial<Pick<AdminApplicationApiRecord, 'status' | 'consultant' | 'admin_notes'>>
    ) => {
      const response = await apiClient.patch<AdminApplicationApiRecord>(
        `/applications/admin/applications/${applicationId}/`,
        data
      );
      return response.data;
    },
    opportunities: async (params?: {
      category?: OpportunityApiRecord['category'];
      source?: string;
      verification_status?: AdminOpportunitySourceRecordApiRecord['verification_status'];
      status?: OpportunityApiRecord['status'];
      is_published?: boolean;
      country?: string;
      level?: OpportunityApiRecord['level'];
      education?: OpportunityApiRecord['level'];
      nationality?: string;
      compensation_status?: OpportunityApiRecord['compensation_status'];
      employment_type?: OpportunityApiRecord['employment_type'];
      work_mode?: OpportunityApiRecord['work_mode'];
      search?: string;
      page?: number;
      ordering?: string;
    }) => {
      const response = await apiClient.get<PaginatedResponse<OpportunityApiRecord>>(
        '/admin/opportunities/',
        { params }
      );
      return response.data;
    },
    createOpportunity: async (data: Partial<OpportunityApiRecord>) => {
      const response = await apiClient.post<OpportunityApiRecord>(
        '/admin/opportunities/',
        data
      );
      return response.data;
    },
    updateOpportunity: async (
      slug: string,
      data: Partial<OpportunityApiRecord>
    ) => {
      const response = await apiClient.patch<OpportunityApiRecord>(
        `/admin/opportunities/${slug}/`,
        data
      );
      return response.data;
    },
    archiveOpportunity: async (slug: string) => {
      const response = await apiClient.post<OpportunityApiRecord>(
        `/admin/opportunities/${slug}/archive/`,
        {}
      );
      return response.data;
    },
    scholarships: async (params?: {
      search?: string;
      status?: ScholarshipApiRecord['status'];
      is_published?: boolean;
      is_featured?: boolean;
      page?: number;
      ordering?: string;
    }) => {
      const response = await apiClient.get<PaginatedResponse<ScholarshipApiRecord>>(
        '/scholarships/admin/',
        { params }
      );
      return response.data;
    },
    createScholarship: async (
      data: Partial<ScholarshipApiRecord> & { source_url: string }
    ) => {
      const response = await apiClient.post<ScholarshipApiRecord>(
        '/scholarships/admin/',
        data
      );
      return response.data;
    },
    updateScholarship: async (
      slug: string,
      data: Partial<ScholarshipApiRecord>
    ) => {
      const response = await apiClient.patch<ScholarshipApiRecord>(
        `/scholarships/admin/${slug}/`,
        data
      );
      return response.data;
    },
    replaceScholarshipEvidence: async (
      slug: string,
      sourceUrl: string,
    ) => {
      const response = await apiClient.post<ScholarshipApiRecord>(
        `/scholarships/admin/${slug}/replace-evidence/`,
        { source_url: sourceUrl },
      );
      return response.data;
    },
    publishScholarship: async (slug: string) => {
      const response = await apiClient.post<ScholarshipApiRecord>(
        `/scholarships/admin/${slug}/publish/`,
        {}
      );
      return response.data;
    },
    rejectScholarship: async (slug: string) => {
      const response = await apiClient.post<ScholarshipApiRecord>(
        `/scholarships/admin/${slug}/reject/`,
        {}
      );
      return response.data;
    },
    archiveScholarship: async (slug: string) => {
      const response = await apiClient.post<ScholarshipApiRecord>(
        `/scholarships/admin/${slug}/archive/`,
        {}
      );
      return response.data;
    },
    universities: async (params?: {
      search?: string;
      is_active?: boolean;
      page?: number;
    }) => {
      const response = await apiClient.get<PaginatedResponse<UniversityApiRecord>>(
        '/universities/admin/',
        { params }
      );
      return response.data;
    },
    createUniversity: async (data: Partial<UniversityApiRecord>) => {
      const response = await apiClient.post<UniversityApiRecord>(
        '/universities/admin/',
        data
      );
      return response.data;
    },
    updateUniversity: async (
      slug: string,
      data: Partial<UniversityApiRecord>
    ) => {
      const response = await apiClient.patch<UniversityApiRecord>(
        `/universities/admin/${slug}/`,
        data
      );
      return response.data;
    },
    archiveUniversity: async (slug: string) => {
      const response = await apiClient.post<UniversityApiRecord>(
        `/universities/admin/${slug}/archive/`,
        {}
      );
      return response.data;
    },
    restoreUniversity: async (slug: string) => {
      const response = await apiClient.post<UniversityApiRecord>(
        `/universities/admin/${slug}/restore/`,
        {}
      );
      return response.data;
    },
    destinations: async (params?: {
      search?: string;
      is_active?: boolean;
      page?: number;
    }) => {
      const response = await apiClient.get<PaginatedResponse<DestinationApiRecord>>(
        '/destinations/admin/',
        { params }
      );
      return response.data;
    },
    createDestination: async (data: Partial<DestinationApiRecord>) => {
      const response = await apiClient.post<DestinationApiRecord>(
        '/destinations/admin/',
        data
      );
      return response.data;
    },
    updateDestination: async (
      slug: string,
      data: Partial<DestinationApiRecord>
    ) => {
      const response = await apiClient.patch<DestinationApiRecord>(
        `/destinations/admin/${slug}/`,
        data
      );
      return response.data;
    },
    archiveDestination: async (slug: string) => {
      const response = await apiClient.post<DestinationApiRecord>(
        `/destinations/admin/${slug}/archive/`,
        {}
      );
      return response.data;
    },
    restoreDestination: async (slug: string) => {
      const response = await apiClient.post<DestinationApiRecord>(
        `/destinations/admin/${slug}/restore/`,
        {}
      );
      return response.data;
    },
    reports: async () => {
      const response = await apiClient.get<AdminReportApiRecord>(
        '/applications/admin/reports/'
      );
      return response.data;
    },
    exportReport: async () => {
      const response = await apiClient.get<Blob>(
        '/applications/admin/reports/export/',
        { responseType: 'blob' }
      );
      return response.data;
    },
    users: async (params?: {
      page?: number;
      search?: string;
      role?: UserApiRecord['role'] | '';
      is_active?: boolean;
      is_verified?: boolean;
    }) => {
      const response = await apiClient.get<PaginatedResponse<UserApiRecord>>(
        '/auth/users/',
        { params }
      );
      return response.data;
    },
    updateUser: async (
      userId: string,
      data: Partial<Pick<UserApiRecord, 'first_name' | 'last_name' | 'phone_number' | 'role'>>
        & { is_active?: boolean }
    ) => {
      const response = await apiClient.patch<UserApiRecord>(
        `/auth/users/${userId}/`,
        data
      );
      return response.data;
    },
    sources: async (params?: {
      page?: number;
      search?: string;
      is_active?: boolean;
      reliability_status?: string;
      ordering?: string;
    }) => {
      const response = await apiClient.get<PaginatedResponse<AdminOpportunitySourceApiRecord>>(
        '/opportunities/admin/sources/',
        { params }
      );
      return response.data;
    },
    createSource: async (data: Partial<AdminOpportunitySourceApiRecord>) => {
      const response = await apiClient.post<AdminOpportunitySourceApiRecord>(
        '/opportunities/admin/sources/',
        data
      );
      return response.data;
    },
    updateSource: async (
      sourceId: string,
      data: Partial<AdminOpportunitySourceApiRecord>
    ) => {
      const response = await apiClient.patch<AdminOpportunitySourceApiRecord>(
        `/opportunities/admin/sources/${sourceId}/`,
        data
      );
      return response.data;
    },
    collectSource: async (sourceId: string) => {
      const response = await apiClient.post<AdminCollectionRunApiRecord>(
        `/opportunities/admin/sources/${sourceId}/collect/`,
        {}
      );
      return response.data;
    },
    collectionRuns: async (params?: {
      page?: number;
      source?: string;
      status?: AdminCollectionRunApiRecord['status'] | '';
      ordering?: string;
    }) => {
      const response = await apiClient.get<PaginatedResponse<AdminCollectionRunApiRecord>>(
        '/opportunities/admin/collection-runs/',
        { params }
      );
      return response.data;
    },
    sourceRecords: async (params?: {
      page?: number;
      source?: string;
      verification_status?: AdminOpportunitySourceRecordApiRecord['verification_status'] | '';
      record_kind?: AdminOpportunitySourceRecordApiRecord['record_kind'] | '';
      search?: string;
    }) => {
      const response = await apiClient.get<PaginatedResponse<AdminOpportunitySourceRecordApiRecord>>(
        '/opportunities/admin/source-records/',
        { params }
      );
      return response.data;
    },
    telegramSubmissions: async (params?: {
      page?: number;
      search?: string;
      status?: TelegramSubmissionApiRecord['status'] | '';
      verification_status?: TelegramSubmissionApiRecord['verification_status'] | '';
      processing_status?: TelegramSubmissionApiRecord['processing_status'] | '';
    }) => {
      const response = await apiClient.get<PaginatedResponse<TelegramSubmissionApiRecord>>(
        '/opportunities/admin/telegram-submissions/',
        { params }
      );
      return response.data;
    },
    updateTelegramSubmission: async (
      submissionId: string,
      data: { extracted_data: TelegramExtractedOpportunityData }
    ) => {
      const response = await apiClient.patch<TelegramSubmissionApiRecord>(
        `/opportunities/admin/telegram-submissions/${submissionId}/`,
        data
      );
      return response.data;
    },
    retryTelegramSubmissionSearch: async (submissionId: string) => {
      const response = await apiClient.post<TelegramSubmissionApiRecord>(
        `/opportunities/admin/telegram-submissions/${submissionId}/retry-search/`,
        {}
      );
      return response.data;
    },
    verifyTelegramSubmission: async (
      submissionId: string,
      data: {
        official_source_url: string;
        official_application_url: string;
      }
    ) => {
      const response = await apiClient.post<TelegramSubmissionApiRecord>(
        `/opportunities/admin/telegram-submissions/${submissionId}/verify/`,
        data
      );
      return response.data;
    },
    rejectTelegramSubmission: async (submissionId: string, reason: string) => {
      const response = await apiClient.post<TelegramSubmissionApiRecord>(
        `/opportunities/admin/telegram-submissions/${submissionId}/reject/`,
        { reason }
      );
      return response.data;
    },
    approveTelegramSubmission: async (submissionId: string) => {
      const response = await apiClient.post<TelegramSubmissionApiRecord>(
        `/opportunities/admin/telegram-submissions/${submissionId}/approve/`,
        {}
      );
      return response.data;
    },
    publishTelegramSubmission: async (submissionId: string) => {
      const response = await apiClient.post<TelegramSubmissionApiRecord>(
        `/opportunities/admin/telegram-submissions/${submissionId}/publish/`,
        {}
      );
      return response.data;
    },
    moderateSourceRecord: async (
      recordId: string,
      action: 'verify' | 'reject' | 'needs-review'
    ) => {
      const response = await apiClient.post<AdminOpportunitySourceRecordApiRecord>(
        `/opportunities/admin/source-records/${recordId}/${action}/`,
        {}
      );
      return response.data;
    },
    services: async (params?: {
      page?: number;
      category?: string;
      is_active?: boolean;
      search?: string;
    }) => {
      const response = await apiClient.get<PaginatedResponse<AdminServiceApiRecord>>(
        '/services/admin/',
        { params }
      );
      return response.data;
    },
    createService: async (data: Partial<AdminServiceApiRecord>) => {
      const response = await apiClient.post<AdminServiceApiRecord>(
        '/services/admin/',
        data
      );
      return response.data;
    },
    updateService: async (
      serviceId: string,
      data: Partial<AdminServiceApiRecord>
    ) => {
      const response = await apiClient.patch<AdminServiceApiRecord>(
        `/services/admin/${serviceId}/`,
        data
      );
      return response.data;
    },
    consultations: async (params?: {
      page?: number;
      status?: AdminConsultationApiRecord['status'] | '';
      search?: string;
      consultant?: string;
    }) => {
      const response = await apiClient.get<PaginatedResponse<AdminConsultationApiRecord>>(
        '/consultations/admin/',
        { params }
      );
      return response.data;
    },
    updateConsultation: async (
      consultationId: string,
      data: Pick<AdminConsultationApiRecord, 'status'> & {
        consultant?: string;
        service?: string | null;
      }
    ) => {
      const response = await apiClient.patch<AdminConsultationApiRecord>(
        `/consultations/admin/${consultationId}/`,
        data
      );
      return response.data;
    },
    auditEvents: async (params?: {
      page?: number;
      action?: string;
      search?: string;
    }) => {
      const response = await apiClient.get<PaginatedResponse<SecurityAuditEventApiRecord>>(
        '/auth/security/audit/',
        { params }
      );
      return response.data;
    },
  },

  scholarships: {
    list: async (params?: {
      country?: string;
      provider?: string;
      type?: string;
      funding?: string;
      level?: string;
      program_type?: string;
      provider_type?: string;
      funding_type?: string;
      nationality?: string;
      status?: string;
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
      is_featured?: boolean;
      search?: string;
      ordering?: string;
      page?: number;
    }) => {
      const response = await apiClient.get<PaginatedResponse<ScholarshipApiRecord>>(
        '/scholarships/',
        { params }
      );
      return response.data;
    },

    previewRecords: async (): Promise<ScholarshipSourcePreviewResponse> => {
      const response = await apiClient.get<ScholarshipSourcePreviewResponse>(
        '/scholarships/preview-records/'
      );
      return response.data;
    },

    eligibleForMe: async (): Promise<PersonalizedScholarshipsResponse> => {
      const response = await apiClient.get<PersonalizedScholarshipsResponse>(
        '/scholarships/eligible-for-me/'
      );
      return response.data;
    },

    get: async (slug: string) => {
      const response = await apiClient.get<ScholarshipApiRecord>(
        `/scholarships/${slug}/`
      );
      return response.data;
    },
  },

  universities: {
    list: async (params?: {
      country?: string;
      city?: string;
      type?: string;
      is_featured?: boolean;
      is_partner?: boolean;
      search?: string;
      ordering?: string;
      page?: number;
    }) => {
      const response = await apiClient.get<PaginatedResponse<UniversityApiRecord>>(
        '/universities/',
        { params }
      );
      return response.data;
    },

    get: async (slug: string) => {
      const response = await apiClient.get<UniversityApiRecord>(
        `/universities/${slug}/`
      );
      return response.data;
    },
  },

  destinations: {
    list: async (params?: {
      is_popular?: boolean;
      is_featured?: boolean;
      english_required?: boolean;
      work_while_studying?: boolean;
      search?: string;
      ordering?: string;
      page?: number;
    }) => {
      const response = await apiClient.get<PaginatedResponse<DestinationApiRecord>>(
        '/destinations/',
        { params }
      );
      return response.data;
    },

    get: async (slug: string) => {
      const response = await apiClient.get<DestinationApiRecord>(
        `/destinations/${slug}/`
      );
      return response.data;
    },
  },

  services: {
    list: async (params?: {
      category?: string;
      is_featured?: boolean;
      search?: string;
      ordering?: string;
      page?: number;
    }) => {
      const response = await apiClient.get<PaginatedResponse<ServiceApiRecord>>(
        '/services/',
        { params }
      );
      return response.data;
    },

    get: async (slug: string) => {
      const response = await apiClient.get<ServiceApiRecord>(
        `/services/${slug}/`
      );
      return response.data;
    },
  },

  opportunities: {
    list: async (params?: {
      category?: OpportunityApiRecord['category'];
      source?: string;
      verification_status?: AdminOpportunitySourceRecordApiRecord['verification_status'];
      status?: OpportunityApiRecord['status'];
      is_published?: boolean;
      country?: string;
      level?: OpportunityApiRecord['level'];
      education?: OpportunityApiRecord['level'];
      nationality?: string;
      compensation_status?: OpportunityApiRecord['compensation_status'];
      employment_type?: OpportunityApiRecord['employment_type'];
      work_mode?: OpportunityApiRecord['work_mode'];
      search?: string;
      page?: number;
      ordering?: string;
    }) => {
      const response = await apiClient.get<OpportunityFeedApiResponse>(
        '/opportunities/',
        { params }
      );
      return response.data;
    },

    create: async (data: Partial<OpportunityApiRecord>) => {
      const response = await apiClient.post<OpportunityApiRecord>(
        '/opportunities/',
        data
      );
      return response.data;
    },

    update: async (slug: string, data: Partial<OpportunityApiRecord>) => {
      const response = await apiClient.patch<OpportunityApiRecord>(
        `/opportunities/${slug}/`,
        data
      );
      return response.data;
    },

    forYou: async (params?: { page?: number }) => {
      const response = await apiClient.get<PaginatedResponse<PersonalizedOpportunityResult>>(
        '/opportunities/for-you/',
        { params }
      );
      return response.data;
    },

    get: async (slug: string) => {
      const response = await apiClient.get<OpportunityApiRecord>(
        `/opportunities/${slug}/`
      );
      return response.data;
    },
  },

  countries: {
    list: async () => {
      const response = await apiClient.get<CountryApiRecord[]>('/countries/');
      return response.data;
    },
    users: async (params?: { page?: number }) => {
      const response = await apiClient.get<PaginatedResponse<UserApiRecord>>(
        '/auth/users/',
        { params }
      );
      return response.data;
    },
    updateUser: async (
      userId: string,
      data: Partial<Pick<UserApiRecord, 'first_name' | 'last_name' | 'phone_number' | 'role'>>
        & { is_active?: boolean }
    ) => {
      const response = await apiClient.patch<UserApiRecord>(
        `/auth/users/${userId}/`,
        data
      );
      return response.data;
    },
    auditEvents: async (params?: { page?: number }) => {
      const response = await apiClient.get<PaginatedResponse<SecurityAuditEventApiRecord>>(
        '/auth/security/audit/',
        { params }
      );
      return response.data;
    },
  },
};

export function getCurrentUserFromStorage(): UserApiRecord | null {
  return currentUser;
}

export function isAuthenticated(): boolean {
  return currentUser !== null;
}

export default apiClient;

export type ScholarshipMatchStatus =
  | 'ELIGIBLE'
  | 'NOT_ELIGIBLE'
  | 'NEEDS_VERIFICATION';

export interface ScholarshipMatchApiRecord {
  status: ScholarshipMatchStatus;
  match_percentage: number;
  match_confidence: number;
  matched_criteria: string[];
  reasons: string[];
  needs_verification: string[];
}

export interface PersonalizedScholarshipResult {
  scholarship: ScholarshipApiRecord;
  match: ScholarshipMatchApiRecord;
}

export interface PersonalizedScholarshipsResponse {
  count: number;
  results: PersonalizedScholarshipResult[];
}
