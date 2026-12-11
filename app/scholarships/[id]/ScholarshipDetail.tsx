'use client';

import { useEffect, useState, useSyncExternalStore } from 'react';
import axios from 'axios';
import Link from 'next/link';
import { Navigation } from '@/components/layout/Navigation';
import { Footer } from '@/components/layout/Footer';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Calendar, MapPin, Award, CheckCircle2, ExternalLink, ArrowLeft, Clock } from 'lucide-react';
import { formatDate, calculateDaysUntil } from '@/lib/utils';
import { getScholarship } from '@/lib/api/scholarships';
import { Scholarship } from '@/types';
import { getApiErrorMessage } from '@/lib/api/errors';

const subscribeToNothing = () => () => {};
const getClientSnapshot = () => true;
const getServerSnapshot = () => false;

function formatNationalityCode(code: string): string {
  if (!/^[A-Z]{2}$/.test(code)) return code;
  const countryName = new Intl.DisplayNames(['en'], { type: 'region' }).of(code);
  return countryName && countryName !== code ? `${countryName} (${code})` : code;
}

function formatConfirmedBoolean(value: boolean | null | undefined): string {
  if (value === null || value === undefined) return 'Not confirmed';
  return value ? 'Yes' : 'No';
}

export default function ScholarshipDetail({ id }: { id: string }) {
  const [scholarship, setScholarship] = useState<Scholarship | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [loadErrorMessage, setLoadErrorMessage] = useState('');
  const [notFound, setNotFound] = useState(false);
  const [retryCount, setRetryCount] = useState(0);
  const mounted = useSyncExternalStore(
    subscribeToNothing,
    getClientSnapshot,
    getServerSnapshot
  );

  useEffect(() => {
    let active = true;
    getScholarship(id)
      .then((item) => {
        if (active) setScholarship(item);
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (axios.isAxiosError(error) && error.response?.status === 404) {
          setNotFound(true);
        } else {
          setLoadError(true);
          setLoadErrorMessage(getApiErrorMessage(error, 'Scholarship details could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [id, retryCount]);

  if (loading) {
    return (
      <div className="min-h-screen flex flex-col">
        <Navigation />
        <p className="flex-1 flex items-center justify-center text-gray-600" role="status">
          Loading scholarship details…
        </p>
        <Footer />
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="min-h-screen flex flex-col">
        <Navigation />
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center" role="alert">
            <h1 className="text-2xl font-bold text-gray-900 mb-4">Scholarship details could not be loaded</h1>
            <p className="text-gray-600 mb-4">{loadErrorMessage}</p>
            <Button
              variant="primary"
              onClick={() => {
                setLoading(true);
                setLoadError(false);
                setLoadErrorMessage('');
                setNotFound(false);
                setRetryCount((count) => count + 1);
              }}
            >
              Try Again
            </Button>
          </div>
        </div>
        <Footer />
      </div>
    );
  }

  if (notFound || !scholarship) {
    return (
      <div className="min-h-screen flex flex-col">
        <Navigation />
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <h1 className="text-2xl font-bold text-gray-900 mb-4">Scholarship Not Found</h1>
            <Link href="/scholarships">
              <Button variant="primary">Back to Scholarships</Button>
            </Link>
          </div>
        </div>
        <Footer />
      </div>
    );
  }

  const daysLeft = mounted ? calculateDaysUntil(scholarship.deadline) : 0;
  const isUrgent = daysLeft > 0 && daysLeft <= 30;

  return (
    <div className="min-h-screen flex flex-col">
      <Navigation />

      {/* Breadcrumb */}
      <div className="bg-gray-50 border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <Link href="/scholarships" className="text-primary-600 hover:text-primary-700 flex items-center text-sm">
            <ArrowLeft size={16} className="mr-1" />
            Back to Scholarships
          </Link>
        </div>
      </div>

      <div className="flex-1 bg-gray-50 py-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            {/* Main Content */}
            <div className="lg:col-span-2">
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap gap-2 mb-4">
                    {scholarship.programType === 'ERASMUS_MUNDUS_PROGRAM_REFERENCE' ? (
                      <Badge variant="warning">Programme catalogue reference</Badge>
                    ) : (
                      <Badge variant={scholarship.type === 'Full' ? 'success' : 'info'}>
                        {scholarship.type} Scholarship
                      </Badge>
                    )}
                    {scholarship.featured && (
                      <Badge variant="warning">⭐ Featured</Badge>
                    )}
                    {mounted && daysLeft > 0 && (
                      <Badge variant={isUrgent ? 'danger' : 'warning'}>
                        {daysLeft} days left
                      </Badge>
                    )}
                  </div>
                  <CardTitle className="text-3xl mb-2">{scholarship.title}</CardTitle>
                  <CardDescription className="text-lg">{scholarship.provider}</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="space-y-6">
                    {/* Overview */}
                    <div>
                      <h3 className="text-xl font-semibold text-gray-900 mb-3">Overview</h3>
                      <p className="text-gray-700">{scholarship.description}</p>
                    </div>

                    {/* Key Information */}
                    <div>
                      <h3 className="text-xl font-semibold text-gray-900 mb-3">Key Information</h3>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div className="flex items-start">
                          <MapPin className="text-primary-600 mr-2 mt-1 flex-shrink-0" size={20} />
                          <div>
                            <p className="font-semibold text-gray-900">Country</p>
                            <p className="text-gray-600">{scholarship.country}</p>
                          </div>
                        </div>
                        <div className="flex items-start">
                          <Award className="text-primary-600 mr-2 mt-1 flex-shrink-0" size={20} />
                          <div>
                            <p className="font-semibold text-gray-900">Amount</p>
                            <p className="text-gray-600">{scholarship.amount}</p>
                          </div>
                        </div>
                        <div className="flex items-start">
                          <Calendar className="text-primary-600 mr-2 mt-1 flex-shrink-0" size={20} />
                          <div>
                            <p className="font-semibold text-gray-900">Deadline</p>
                            <p className="text-gray-600">
                              {scholarship.deadline
                                ? formatDate(scholarship.deadline)
                                : 'Not listed by source'}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-start">
                          <CheckCircle2 className="text-primary-600 mr-2 mt-1 flex-shrink-0" size={20} />
                          <div>
                            <p className="font-semibold text-gray-900">Level</p>
                            <p className="text-gray-600">{scholarship.level}</p>
                          </div>
                        </div>
                      </div>
                    </div>

                    <section>
                      <h3 className="text-xl font-semibold text-gray-900 mb-3">Funding and study details</h3>
                      <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
                        <div>
                          <dt className="font-semibold text-gray-800">Funding status</dt>
                          <dd className="text-gray-700">
                            {!scholarship.fundingType || scholarship.fundingType === 'UNKNOWN'
                              ? 'Not confirmed'
                              : scholarship.fundingType.replaceAll('_', ' ').toLowerCase()}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Program category</dt>
                          <dd className="text-gray-700">
                            {!scholarship.programType || scholarship.programType === 'UNKNOWN'
                              ? 'Not confirmed'
                              : scholarship.programType === 'GENERAL'
                                ? 'General scholarship'
                                : scholarship.programType === 'ERASMUS_MUNDUS_PROGRAM_REFERENCE'
                                  ? 'Erasmus Mundus catalogue reference'
                                  : scholarship.programType.replaceAll('_', ' ').toLowerCase()}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Provider category</dt>
                          <dd className="text-gray-700">
                            {!scholarship.providerType || scholarship.providerType === 'UNKNOWN'
                              ? 'Not confirmed'
                              : scholarship.providerType.replaceAll('_', ' ').toLowerCase()}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Tuition coverage</dt>
                          <dd className="text-gray-700">
                            {scholarship.tuitionCoveragePercent === null
                              || scholarship.tuitionCoveragePercent === undefined
                              ? 'Not confirmed'
                              : `${scholarship.tuitionCoveragePercent}%`}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Monthly stipend</dt>
                          <dd className="text-gray-700">
                            {scholarship.monthlyStipendAmount === null
                              || scholarship.monthlyStipendAmount === undefined
                              ? 'Not confirmed'
                              : `${scholarship.monthlyStipendAmount} ${scholarship.stipendCurrency || ''}`.trim()}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Accommodation</dt>
                          <dd className="text-gray-700">{formatConfirmedBoolean(scholarship.accommodationProvided)}</dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Travel support</dt>
                          <dd className="text-gray-700">{formatConfirmedBoolean(scholarship.travelSupport)}</dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Health insurance</dt>
                          <dd className="text-gray-700">{formatConfirmedBoolean(scholarship.healthInsurance)}</dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Application fee</dt>
                          <dd className="text-gray-700">
                            {scholarship.applicationFee === null
                              || scholarship.applicationFee === undefined
                              ? 'Not confirmed'
                              : Number(scholarship.applicationFee) === 0
                                ? 'No fee'
                                : `${scholarship.applicationFee} ${scholarship.applicationFeeCurrency || ''}`.trim()}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Minimum GPA</dt>
                          <dd className="text-gray-700">{scholarship.requiredGpa || 'Not confirmed'}</dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Work experience</dt>
                          <dd className="text-gray-700">
                            {scholarship.minimumWorkExperienceYears === null
                              || scholarship.minimumWorkExperienceYears === undefined
                              ? 'Not confirmed'
                              : `${scholarship.minimumWorkExperienceYears} years`}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Age range</dt>
                          <dd className="text-gray-700">
                            {scholarship.minimumAge == null && scholarship.maximumAge == null
                              ? 'Not confirmed'
                              : `${scholarship.minimumAge ?? 'No minimum'} – ${scholarship.maximumAge ?? 'No maximum'}`}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Minimum English test scores</dt>
                          <dd className="text-gray-700">
                            {scholarship.englishScoreRequirements === null
                              || scholarship.englishScoreRequirements === undefined
                              ? 'Not confirmed'
                              : Object.entries(scholarship.englishScoreRequirements)
                                .map(([test, score]) => `${test}: ${score}`)
                                .join(', ') || 'No minimum score specified'}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">English test requirement</dt>
                          <dd className="text-gray-700">
                            {scholarship.requiredEnglishTests === null
                              || scholarship.requiredEnglishTests === undefined
                              ? 'Not confirmed'
                              : scholarship.requiredEnglishTests.length === 0
                                ? 'No English test required'
                                : scholarship.requiredEnglishTests.join(', ')}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Application opens</dt>
                          <dd className="text-gray-700">
                            {scholarship.applicationOpenDate
                              ? formatDate(scholarship.applicationOpenDate)
                              : 'Not confirmed'}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Study start</dt>
                          <dd className="text-gray-700">
                            {scholarship.studyStartDate
                              ? formatDate(scholarship.studyStartDate)
                              : 'Not confirmed'}
                          </dd>
                        </div>
                        <div>
                          <dt className="font-semibold text-gray-800">Duration</dt>
                          <dd className="text-gray-700">{scholarship.duration || 'Not confirmed'}</dd>
                        </div>
                      </dl>
                    </section>

                    {/* Eligibility */}
                    <div>
                      <h3 className="text-xl font-semibold text-gray-900 mb-3">Eligibility Requirements</h3>
                      {scholarship.eligibility.length > 0 ? (
                        <ul className="space-y-2">
                          {scholarship.eligibility.map((req, idx) => (
                            <li key={idx} className="flex items-start">
                              <CheckCircle2 size={20} className="text-green-600 mr-2 mt-0.5 flex-shrink-0" />
                              <span className="text-gray-700">{req}</span>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-gray-700">Eligibility details are not provided in this listing. Confirm them with the official provider.</p>
                      )}
                      <p className="mt-3 text-gray-700">
                        {scholarship.nationalityEligibility === 'ALL'
                          ? 'Open to all nationalities, subject to any exclusions listed below.'
                          : scholarship.nationalityEligibility === 'SPECIFIC'
                            ? 'Nationality eligibility is limited to the confirmed countries listed below.'
                            : 'Nationality eligibility has not been confirmed. Check directly with the scholarship provider.'}
                      </p>
                      {scholarship.eligibleNationalities && scholarship.eligibleNationalities.length > 0 && (
                        <p className="mt-2 text-gray-700">
                          Eligible: {scholarship.eligibleNationalities.map(formatNationalityCode).join(', ')}.
                        </p>
                      )}
                      {scholarship.excludedNationalities && scholarship.excludedNationalities.length > 0 && (
                        <p className="mt-2 text-gray-700">
                          Excluded: {scholarship.excludedNationalities.map(formatNationalityCode).join(', ')}.
                        </p>
                      )}
                      <p className="mt-2 text-gray-700">
                        {scholarship.residenceEligibility === 'ALL'
                          ? 'Residence: all countries, subject to exclusions.'
                          : scholarship.residenceEligibility === 'SPECIFIC'
                            ? `Residence restrictions: ${(scholarship.eligibleResidenceCountries ?? []).map(formatNationalityCode).join(', ') || 'not fully specified'}.`
                            : 'Residence eligibility has not been confirmed.'}
                      </p>
                      {scholarship.excludedResidenceCountries
                        && scholarship.excludedResidenceCountries.length > 0 && (
                        <p className="mt-2 text-gray-700">
                          Excluded countries of residence: {scholarship.excludedResidenceCountries.map(formatNationalityCode).join(', ')}.
                        </p>
                      )}
                    </div>
                    <div>
                      <h3 className="text-xl font-semibold text-gray-900 mb-3">Required Documents</h3>
                      {scholarship.documentsRequired && scholarship.documentsRequired.length > 0 ? (
                        <ul className="list-inside list-disc space-y-2 text-gray-700">
                          {scholarship.documentsRequired.map((document, index) => (
                            <li key={`${document}-${index}`}>{document}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-gray-700">
                          Required documents are not specified in this listing. Confirm the current requirements with the official provider.
                        </p>
                      )}
                    </div>

                    {/* Fields of Study */}
                    {scholarship.fields.length > 0 && (
                      <section>
                        <h3 className="text-xl font-semibold text-gray-900 mb-3">Fields of Study</h3>
                        <div className="flex flex-wrap gap-2">
                          {scholarship.fields.map((field, idx) => (
                            <Badge key={idx} variant="default">{field}</Badge>
                          ))}
                        </div>
                      </section>
                    )}
                    {scholarship.requiredSkills && scholarship.requiredSkills.length > 0 && (
                      <section>
                        <h3 className="text-xl font-semibold text-gray-900 mb-3">Required skills</h3>
                        <div className="flex flex-wrap gap-2">
                          {scholarship.requiredSkills.map((skill) => (
                            <Badge key={skill} variant="default">{skill}</Badge>
                          ))}
                        </div>
                      </section>
                    )}
                    <section>
                      <h3 className="text-xl font-semibold text-gray-900 mb-3">
                        {scholarship.programType === 'ERASMUS_MUNDUS_PROGRAM_REFERENCE'
                          ? 'Official catalogue source'
                          : 'Verified sources'}
                      </h3>
                      {scholarship.verifiedSources && scholarship.verifiedSources.length > 0 ? (
                        <ul className="space-y-2">
                          {scholarship.verifiedSources.map((source) => (
                            <li key={`${source.url}-${source.verified_at}`}>
                              <a
                                href={source.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-2 text-primary-700 underline underline-offset-2"
                              >
                                {source.organization || 'Official source'}
                                <ExternalLink size={15} aria-hidden="true" />
                              </a>
                              <p className="text-sm text-gray-600">
                                {scholarship.programType === 'ERASMUS_MUNDUS_PROGRAM_REFERENCE'
                                  ? 'Feed entry date: '
                                  : 'Verified '}
                                {new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(new Date(source.verified_at))}
                              </p>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-gray-700">No verified source details are available for this scholarship.</p>
                      )}
                    </section>
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Sidebar */}
            <div className="lg:col-span-1">
              <div className="sticky top-24 space-y-6">
                {/* Application CTA */}
                <Card>
                  <CardHeader>
                    <CardTitle className="text-lg">
                      {scholarship.programType === 'ERASMUS_MUNDUS_PROGRAM_REFERENCE'
                        ? 'Programme information'
                        : 'Ready to Apply?'}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {scholarship.applicationLink && (
                      <a
                        href={scholarship.applicationLink}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="block"
                      >
                        <Button variant="primary" className="w-full" size="lg">
                          <ExternalLink size={20} className="mr-2" />
                          {scholarship.programType === 'ERASMUS_MUNDUS_PROGRAM_REFERENCE'
                            ? 'Visit programme website'
                            : 'Apply Now'}
                        </Button>
                      </a>
                    )}
                    <Link href="/contact" className="block">
                      <Button variant="outline" className="w-full">
                        Get Application Help
                      </Button>
                    </Link>
                  </CardContent>
                </Card>

                {/* Deadline Reminder */}
                <Card className={daysLeft > 0 && isUrgent ? 'border-2 border-orange-500' : ''}>
                  <CardHeader>
                    <CardTitle className="text-lg flex items-center">
                      <Clock size={20} className="mr-2 text-primary-600" />
                      Application Deadline
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-2xl font-bold text-gray-900 mb-1">
                      {scholarship.deadline
                        ? formatDate(scholarship.deadline)
                        : 'Not listed by source'}
                    </p>
                    {!scholarship.deadline ? (
                      <p className="text-sm text-gray-600">Confirm application dates with the programme provider.</p>
                    ) : mounted && daysLeft > 0 ? (
                      <p className={`text-sm ${isUrgent ? 'text-orange-600 font-semibold' : 'text-gray-600'}`}>
                        {daysLeft} days remaining
                      </p>
                    ) : mounted ? (
                      <p className="text-sm text-red-600 font-semibold">Application closed</p>
                    ) : (
                      <p className="text-sm text-gray-600">Loading...</p>
                    )}
                  </CardContent>
                </Card>

                {/* Need Help */}
                <Card className="bg-primary-50">
                  <CardHeader>
                    <CardTitle className="text-lg">Need Assistance?</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    <p className="text-sm text-gray-700">
                      Our expert consultants can help you with:
                    </p>
                    <ul className="text-sm text-gray-700 space-y-1">
                      <li className="flex items-start">
                        <CheckCircle2 size={16} className="text-primary-600 mr-2 mt-0.5" />
                        Application strategy
                      </li>
                      <li className="flex items-start">
                        <CheckCircle2 size={16} className="text-primary-600 mr-2 mt-0.5" />
                        Essay writing and review
                      </li>
                      <li className="flex items-start">
                        <CheckCircle2 size={16} className="text-primary-600 mr-2 mt-0.5" />
                        Document preparation
                      </li>
                      <li className="flex items-start">
                        <CheckCircle2 size={16} className="text-primary-600 mr-2 mt-0.5" />
                        Interview preparation
                      </li>
                    </ul>
                    <Link href="/contact" className="block mt-4">
                      <Button variant="primary" className="w-full" size="sm">
                        {scholarship.programType === 'ERASMUS_MUNDUS_PROGRAM_REFERENCE'
                          ? 'Contact Us About This Programme'
                          : 'Contact Us About This Scholarship'}
                      </Button>
                    </Link>
                  </CardContent>
                </Card>
              </div>
            </div>
          </div>
        </div>
      </div>

      <Footer />
    </div>
  );
}
