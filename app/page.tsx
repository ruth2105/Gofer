'use client';

import { useState, useEffect, useSyncExternalStore } from 'react';
import Link from 'next/link';
import { Navigation } from '@/components/layout/Navigation';
import { Footer } from '@/components/layout/Footer';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { FeedbackState } from '@/components/ui/FeedbackState';
import { SectionHeading } from '@/components/ui/SectionHeading';
import { 
  GraduationCap, 
  Award, 
  BookOpen, 
  Users,
  Globe,
  ArrowRight,
  Check,
  Calendar,
  Search,
} from 'lucide-react';
import { formatDate, calculateDaysUntil } from '@/lib/utils';
import { getScholarships } from '@/lib/api/scholarships';
import { getDestinations } from '@/lib/api/catalogues';
import { api, DestinationApiRecord, OpportunityApiRecord } from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';
import { Scholarship } from '@/types';

const subscribeToNothing = () => () => {};
const getClientSnapshot = () => true;
const getServerSnapshot = () => false;

export default function HomePage() {
  const [featuredScholarships, setFeaturedScholarships] = useState<Scholarship[]>([]);
  const [scholarshipsLoading, setScholarshipsLoading] = useState(true);
  const [scholarshipsError, setScholarshipsError] = useState(false);
  const [destinations, setDestinations] = useState<DestinationApiRecord[]>([]);
  const [destinationsLoading, setDestinationsLoading] = useState(true);
  const [destinationsError, setDestinationsError] = useState(false);
  const [recentOpportunities, setRecentOpportunities] = useState<OpportunityApiRecord[]>([]);
  const [opportunitiesLoading, setOpportunitiesLoading] = useState(true);
  const [opportunitiesError, setOpportunitiesError] = useState('');
  const mounted = useSyncExternalStore(
    subscribeToNothing,
    getClientSnapshot,
    getServerSnapshot
  );
  
  useEffect(() => {
    if (!mounted) return;
    let active = true;
    getScholarships()
      .then((items) => {
        if (active) setFeaturedScholarships(items.slice(0, 4));
      })
      .catch(() => {
        if (active) setScholarshipsError(true);
      })
      .finally(() => {
        if (active) setScholarshipsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [mounted]);

  useEffect(() => {
    if (!mounted) return;
    let active = true;
    getDestinations()
      .then((items) => {
        if (active) setDestinations(items.slice(0, 4));
      })
      .catch(() => {
        if (active) setDestinationsError(true);
      })
      .finally(() => {
        if (active) setDestinationsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [mounted]);

  useEffect(() => {
    if (!mounted) return;
    let active = true;
    api.opportunities.list({ page: 1, ordering: '-created_at' })
    .then((response) => {
      if (active) setRecentOpportunities(response.results.slice(0, 3));
    })
    .catch((error: unknown) => {
      if (active) {
        setOpportunitiesError(
          getApiErrorMessage(error, 'Recent opportunities could not be loaded.')
        );
      }
    })
    .finally(() => {
      if (active) setOpportunitiesLoading(false);
    });

    return () => {
    active = false;
    };
  }, [mounted]);

  return (
    <div className="min-h-screen flex flex-col bg-white">
      <Navigation />
      <main id="main-content" tabIndex={-1} className="flex-1">
      
      <section className="bg-brand-light">
        <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 py-16 sm:px-6 md:py-20 lg:grid-cols-2 lg:px-8">
          <div className="max-w-2xl">
            <p className="mb-5 inline-flex items-center gap-2 rounded-full bg-brand-gold/20 px-3 py-1.5 text-sm font-semibold text-primary-900">
              <span className="h-2 w-2 rounded-full bg-brand-gold" aria-hidden="true" />
              LEARN. PREPARE. APPLY. ACHIEVE.
            </p>
            <h1 className="mb-6 text-4xl font-bold leading-tight tracking-tight text-primary-900 md:text-5xl lg:text-6xl">
              Your Next Opportunity Starts Here.
            </h1>
            <p className="mb-8 max-w-xl text-lg leading-relaxed text-gray-700 md:text-xl">
              Prepare for your English exams, discover international opportunities, and get expert guidance for your study-abroad journey.
            </p>
            <form
              action="/opportunities"
              method="get"
              className="mb-6 flex flex-col gap-2 rounded-xl border border-gray-200 bg-white p-2 shadow-sm sm:flex-row"
              role="search"
              aria-label="Search opportunities"
            >
              <label htmlFor="homepage-opportunity-search" className="sr-only">
                Search by opportunity, organization, or country
              </label>
              <div className="flex min-w-0 flex-1 items-center gap-3 px-3">
                <Search size={20} className="shrink-0 text-gray-400" aria-hidden="true" />
                <input
                  id="homepage-opportunity-search"
                  name="search"
                  type="search"
                  placeholder="Opportunity, organization, or country"
                  className="min-h-12 w-full border-0 bg-transparent text-gray-900 outline-none placeholder:text-gray-500 focus:ring-0"
                />
              </div>
              <Button type="submit" className="w-full sm:w-auto" rightIcon={<ArrowRight size={17} />}>
                Search
              </Button>
            </form>
            <div className="flex flex-col gap-3 sm:flex-row">
              <Link href="/opportunities">
                <Button size="lg" className="w-full sm:w-auto" leftIcon={<Award size={20} />}>
                  Explore Opportunities
                </Button>
              </Link>
              <Link href="/exam-prep">
                <Button size="lg" variant="outline" className="w-full sm:w-auto" leftIcon={<BookOpen size={20} />}>
                  Start Exam Preparation
                </Button>
              </Link>
            </div>
          </div>

          <div className="mx-auto w-full max-w-xl rounded-xl border border-gray-200 bg-white p-5 shadow-sm sm:p-7">
            <div className="mb-5 border-b border-gray-200 pb-5">
              <p className="text-xs font-bold uppercase tracking-[0.14em] text-primary-700">
                Your journey
              </p>
              <h2 className="mt-2 text-2xl font-bold tracking-tight text-primary-900">
                A clearer path forward.
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-gray-600">
                Bring preparation, opportunity discovery, and application guidance together in one place.
              </p>
            </div>
            <div className="space-y-2">
              <Link
                href="/exam-prep"
                className="group flex items-center gap-4 rounded-lg p-3 transition-colors hover:bg-brand-light focus:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold/30"
              >
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-brand-gold/20 text-sm font-bold text-primary-900">01</span>
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold text-primary-900">Prepare with purpose</span>
                  <span className="mt-0.5 block text-sm text-gray-600">IELTS, TOEFL, and Duolingo test guidance</span>
                </span>
                <ArrowRight size={18} className="shrink-0 text-primary-700 transition-transform group-hover:translate-x-1" aria-hidden="true" />
              </Link>
              <Link
                href="/opportunities"
                className="group flex items-center gap-4 rounded-lg p-3 transition-colors hover:bg-brand-light focus:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold/30"
              >
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-brand-gold/20 text-sm font-bold text-primary-900">02</span>
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold text-primary-900">Discover opportunities</span>
                  <span className="mt-0.5 block text-sm text-gray-600">                  Browse official programme references and confirm details with each provider</span>
                </span>
                <ArrowRight size={18} className="shrink-0 text-primary-700 transition-transform group-hover:translate-x-1" aria-hidden="true" />
              </Link>
              <Link
                href="/services"
                className="group flex items-center gap-4 rounded-lg p-3 transition-colors hover:bg-brand-light focus:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold/30"
              >
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-brand-gold/20 text-sm font-bold text-primary-900">03</span>
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold text-primary-900">Apply with guidance</span>
                  <span className="mt-0.5 block text-sm text-gray-600">Find support for your application journey</span>
                </span>
                <ArrowRight size={18} className="shrink-0 text-primary-700 transition-transform group-hover:translate-x-1" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* What We Do - Clear & Practical */}
      <section className="border-y border-gray-200 bg-white py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid md:grid-cols-4 gap-8">
            <div>
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-md bg-brand-gold/20">
                <Award className="text-primary-700" size={24} />
              </div>
              <h3 className="text-lg font-bold text-gray-900 mb-2">Scholarship Search</h3>
              <p className="text-gray-600 text-sm leading-relaxed">
                Browse official Erasmus Mundus programme references. Funding and application status vary; confirm details with each programme.
              </p>
            </div>
            
            <div>
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-md bg-brand-gold/20">
                <BookOpen className="text-primary-700" size={24} />
              </div>
              <h3 className="text-lg font-bold text-gray-900 mb-2">Exam Preparation</h3>
              <p className="text-gray-600 text-sm leading-relaxed">
                Practice materials and guidance for IELTS, TOEFL, and Duolingo English Test.
              </p>
            </div>
            
            <div>
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-md bg-brand-gold/20">
                <GraduationCap className="text-primary-700" size={24} />
              </div>
              <h3 className="text-lg font-bold text-gray-900 mb-2">Gofer Scholar Services</h3>
              <p className="text-gray-600 text-sm leading-relaxed">
                Contact Gofer Scholar to ask which support services are currently available and confirm their terms.
              </p>
            </div>
            
            <div>
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-md bg-brand-gold/20">
                <Users className="text-primary-700" size={24} />
              </div>
              <h3 className="text-lg font-bold text-gray-900 mb-2">Consultation Enquiries</h3>
              <p className="text-gray-600 text-sm leading-relaxed">
                Contact Gofer Scholar to ask about currently available consultation options.
              </p>
            </div>
          </div>
        </div>
      </section>

      {!opportunitiesLoading && (opportunitiesError || recentOpportunities.length > 0) && (
      <section className="bg-white py-14 sm:py-16" aria-labelledby="recent-opportunities-heading">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-[0.14em] text-primary-700">
                Live catalogue
              </p>
              <h2 id="recent-opportunities-heading" className="mt-2 text-3xl font-bold tracking-tight text-primary-900">
                Recent opportunities
              </h2>
              <p className="mt-2 max-w-2xl text-gray-600">
                Published listings from the current catalogue. Confirm requirements and dates with each official provider.
              </p>
            </div>
            <Link
              href="/opportunities"
              className="inline-flex items-center gap-2 font-semibold text-primary-700 hover:text-primary-900"
            >
              Browse all <ArrowRight size={17} aria-hidden="true" />
            </Link>
          </div>

          {opportunitiesError ? (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900" role="alert">
              {opportunitiesError}
              <Link href="/opportunities" className="ml-1 font-semibold underline">
                Browse the catalogue
              </Link>
            </div>
          ) : recentOpportunities.length > 0 ? (
            <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
              {recentOpportunities.map((opportunity) => {
                const source = opportunity.verified_sources[0];
                return (
                  <Card key={opportunity.id} as="article" className="flex h-full flex-col">
                    <CardHeader>
                      <div className="mb-3 flex flex-wrap gap-2">
                        <Badge variant="info">
                          {opportunity.category.replaceAll('_', ' ').toLocaleLowerCase()}
                        </Badge>
                        {opportunity.listing_type === 'CATALOGUE_REFERENCE' && (
                          <Badge variant="warning">Programme reference</Badge>
                        )}
                      </div>
                      <CardTitle className="text-lg">{opportunity.title}</CardTitle>
                      <CardDescription className="mt-1">{opportunity.organization}</CardDescription>
                    </CardHeader>
                    <CardContent className="flex flex-1 flex-col">
                      <p className="line-clamp-3 text-sm leading-6 text-gray-700">
                        {opportunity.short_description || opportunity.description}
                      </p>
                      <div className="mt-4 space-y-2 text-sm text-gray-600">
                        {opportunity.country && <p>{opportunity.country}</p>}
                        <p>
                          Deadline:{' '}
                          {opportunity.application_deadline
                            ? formatDate(opportunity.application_deadline)
                            : 'Not listed by source'}
                        </p>
                        {source && (
                          <p className="text-xs text-gray-500">
                            Source: {source.organization || 'Official provider'} · checked{' '}
                            {formatDate(source.verified_at.slice(0, 10))}
                          </p>
                        )}
                      </div>
                      <Link
                        href={`/opportunities/${encodeURIComponent(opportunity.slug)}`}
                        className="mt-auto inline-flex items-center gap-2 pt-5 font-semibold text-primary-700 hover:text-primary-900"
                      >
                        View details <ArrowRight size={16} aria-hidden="true" />
                      </Link>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          ) : null}
        </div>
      </section>
      )}

      {/* Featured Scholarships - Real Data Focus */}
      {(scholarshipsLoading || scholarshipsError || featuredScholarships.length > 0) && (
      <section className="py-16 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-end justify-between mb-8">
            <SectionHeading
              eyebrow="Official catalogue"
              title="Erasmus Mundus programmes"
              description="Explore official programme references. Funding and application dates vary; confirm current details with each programme."
              className="mb-0"
            />
            <Link href="/scholarships" className="hidden md:block">
              <Button variant="outline" rightIcon={<ArrowRight size={16} />}>
                View All
              </Button>
            </Link>
          </div>
          
          {scholarshipsError ? (
            <FeedbackState
              variant="error"
              title="Featured scholarships could not be loaded."
              description="Please try the scholarship search later."
            />
          ) : scholarshipsLoading ? (
            <FeedbackState
              variant="loading"
              title="Loading scholarship opportunities"
            />
          ) : featuredScholarships.length === 0 ? (
            <FeedbackState
              variant="empty"
              title="No featured scholarships are published right now."
              description="Browse all opportunities to see what is currently available."
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {featuredScholarships.map((scholarship) => {
              const daysLeft = mounted ? calculateDaysUntil(scholarship.deadline) : 0;
              
              return (
                <Link key={scholarship.id} href={`/scholarships/${scholarship.id}`}>
                  <Card hover interactive className="h-full border-l-4 border-l-brand-gold">
                    <CardHeader>
                      <div className="flex items-start justify-between mb-3">
                        <div>
                          <Badge variant="warning" className="mb-2" size="sm">
                            Programme catalogue reference
                          </Badge>
                          <CardTitle className="text-xl mb-1">{scholarship.title}</CardTitle>
                          <CardDescription className="text-base">{scholarship.provider}</CardDescription>
                        </div>
                        <span className="text-3xl ml-4" aria-hidden="true">{scholarship.country === 'United States' ? '🇺🇸' : 
                                                         scholarship.country === 'United Kingdom' ? '🇬🇧' : 
                                                         scholarship.country === 'Germany' ? '🇩🇪' : 
                                                         scholarship.country === 'Australia' ? '🇦🇺' : 
                                                         scholarship.country === 'Canada' ? '🇨🇦' : '🌍'}</span>
                      </div>
                    </CardHeader>
                    <CardContent>
                      <div className="grid grid-cols-2 gap-4 text-sm">
                        <div>
                          <p className="text-gray-500 mb-1">Funding information</p>
                          <p className="font-semibold text-gray-900">{scholarship.amount}</p>
                        </div>
                        <div>
                          <p className="text-gray-500 mb-1">Level</p>
                          <p className="font-semibold text-gray-900">{scholarship.level}</p>
                        </div>
                        <div className="col-span-2">
                          <p className="text-gray-500 mb-1">Application Deadline</p>
                          <div className="flex items-center">
                            <Calendar size={14} className="mr-2 text-gray-400" />
                            <p className="font-semibold text-gray-900">
                              {scholarship.deadline
                                ? formatDate(scholarship.deadline)
                                : 'Not listed by source'}
                            </p>
                            {scholarship.deadline && mounted && daysLeft > 0 && daysLeft <= 60 && (
                              <Badge variant="warning" className="ml-2" size="sm" dot>
                                {daysLeft} days left
                              </Badge>
                            )}
                          </div>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                </Link>
              );
            })}
            </div>
          )}
          
          <div className="text-center mt-8 md:hidden">
            <Link href="/scholarships">
              <Button variant="outline" className="w-full" rightIcon={<ArrowRight size={16} />}>
                View All Scholarships
              </Button>
            </Link>
          </div>
        </div>
      </section>
      )}

      {/* Exam Preparation - Practical & Specific */}
      <section className="bg-brand-light py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <SectionHeading
            eyebrow="Exam preparation"
            title="Choose Your English Exam Path"
            description="Review preparation guidance and use official provider resources. This site does not currently offer interactive practice tests or score predictions."
          />
          
          <div className="grid md:grid-cols-3 gap-6">
            <Link href="/exam-prep/ielts">
              <Card hover interactive className="h-full bg-white" as="article">
                <CardHeader>
                  <p className="mb-3 text-xs font-bold uppercase tracking-[0.14em] text-primary-700">IELTS</p>
                  <CardTitle>IELTS Preparation</CardTitle>
                  <CardDescription>Academic & General Training modules</CardDescription>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-2 text-sm text-gray-700">
                    <li className="flex items-start">
                      <Check size={16} className="mr-2 mt-0.5 flex-shrink-0 text-brand-gold" />
                      Overview of all four test skills
                    </li>
                    <li className="flex items-start">
                      <Check size={16} className="mr-2 mt-0.5 flex-shrink-0 text-brand-gold" />
                      Preparation checklist
                    </li>
                    <li className="flex items-start">
                      <Check size={16} className="mr-2 mt-0.5 flex-shrink-0 text-brand-gold" />
                      Official preparation resources
                    </li>
                  </ul>
                </CardContent>
              </Card>
            </Link>
            
            <Link href="/exam-prep/toefl">
              <Card hover interactive className="h-full bg-white" as="article">
                <CardHeader>
                  <p className="mb-3 text-xs font-bold uppercase tracking-[0.14em] text-primary-700">TOEFL iBT</p>
                  <CardTitle>TOEFL iBT</CardTitle>
                  <CardDescription>Internet-based test format</CardDescription>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-2 text-sm text-gray-700">
                    <li className="flex items-start">
                      <Check size={16} className="mr-2 mt-0.5 flex-shrink-0 text-brand-gold" />
                      Reading, listening, speaking, writing
                    </li>
                    <li className="flex items-start">
                      <Check size={16} className="mr-2 mt-0.5 flex-shrink-0 text-brand-gold" />
                      Preparation checklist
                    </li>
                    <li className="flex items-start">
                      <Check size={16} className="mr-2 mt-0.5 flex-shrink-0 text-brand-gold" />
                      Official preparation resources
                    </li>
                  </ul>
                </CardContent>
              </Card>
            </Link>
            
            <Link href="/exam-prep/duolingo">
              <Card hover interactive className="h-full bg-white" as="article">
                <CardHeader>
                  <p className="mb-3 text-xs font-bold uppercase tracking-[0.14em] text-primary-700">Duolingo English Test</p>
                  <CardTitle>Duolingo English Test</CardTitle>
                  <CardDescription>Convenient online assessment</CardDescription>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-2 text-sm text-gray-700">
                    <li className="flex items-start">
                      <Check size={16} className="mr-2 mt-0.5 flex-shrink-0 text-brand-gold" />
                      Adaptive question formats
                    </li>
                    <li className="flex items-start">
                      <Check size={16} className="mr-2 mt-0.5 flex-shrink-0 text-brand-gold" />
                      Video interview prep
                    </li>
                    <li className="flex items-start">
                      <Check size={16} className="mr-2 mt-0.5 flex-shrink-0 text-brand-gold" />
                      Official preparation resources
                    </li>
                  </ul>
                </CardContent>
              </Card>
            </Link>
          </div>
        </div>
      </section>

      {/* Study Destinations - Authentic Information */}
      {(destinationsLoading || destinationsError || destinations.length > 0) && (
      <section className="py-16 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <SectionHeading
            eyebrow="Study abroad"
            title="Where Students Choose to Study"
            description={destinationsError
              ? 'The destination directory is temporarily unavailable. Browse current official programme references instead.'
              : 'Compare popular destinations for international students.'}
          />
          
          {destinationsLoading ? (
            <FeedbackState variant="loading" title="Loading study destinations" />
          ) : destinationsError ? (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-6 text-center">
              <p className="font-semibold text-gray-900">Destination details are temporarily unavailable.</p>
              <p className="mt-2 text-sm text-gray-700">
                You can still browse the live official programme catalogue and confirm study locations with each programme.
              </p>
              <Link href="/opportunities" className="mt-4 inline-block">
                <Button variant="primary">Browse programme references</Button>
              </Link>
            </div>
          ) : destinations.length === 0 ? (
            <FeedbackState
              variant="empty"
              title="No destinations have been published yet."
            />
          ) : (
            <div className="grid md:grid-cols-2 gap-6">
            {destinations.map((destination) => (
              <Link key={destination.id} href={`/study-abroad/${destination.slug}`}>
                <Card hover interactive className="h-full" as="article">
                  <CardHeader>
                    <div className="flex items-start justify-between mb-3">
                      <div>
                        <div className="flex items-center gap-3 mb-2">
                          <span className="text-4xl" aria-hidden="true">{destination.flag_emoji || '🌍'}</span>
                          <CardTitle className="text-2xl">{destination.name}</CardTitle>
                        </div>
                        <CardDescription className="text-base line-clamp-2">
                          {destination.description}
                        </CardDescription>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-3 text-sm">
                      <div className="flex items-start">
                        <GraduationCap size={16} className="mr-2 mt-0.5 text-gray-400 flex-shrink-0" />
                        <div>
                          <p className="text-gray-500">Listed universities</p>
                          <p className="text-gray-900 font-medium">{destination.total_universities}</p>
                        </div>
                      </div>
                      <div className="flex items-start">
                        <Globe size={16} className="mr-2 mt-0.5 text-gray-400 flex-shrink-0" />
                        <div>
                          <p className="text-gray-500">Primary language</p>
                          <p className="text-gray-900 font-medium">{destination.primary_language || 'Not provided'}</p>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              </Link>
            ))}
            </div>
          )}
          
          <div className="text-center mt-8">
            <Link href={destinationsError ? '/opportunities' : '/study-abroad'}>
              <Button variant="outline" rightIcon={<ArrowRight size={16} />}>
                {destinationsError ? 'Browse Programme References' : 'Compare All Destinations'}
              </Button>
            </Link>
          </div>
        </div>
      </section>
      )}

      {/* How It Works - Clear Student Journey */}
      <section className="border-y border-gray-200 bg-brand-light py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="max-w-3xl mx-auto">
            <SectionHeading
              eyebrow="The process"
              title="Your Study Abroad Journey"
              description="A step-by-step path to studying abroad."
              centered
              className="mb-12"
            />
            
            <div className="space-y-8">
              <div className="flex gap-6">
                <div className="flex-shrink-0">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary-900 text-lg font-bold text-brand-gold">
                    1
                  </div>
                </div>
                <div>
                  <h3 className="text-xl font-bold text-gray-900 mb-2">Explore Opportunities</h3>
                  <p className="text-gray-600 leading-relaxed">
                    Search the official Erasmus Mundus programme catalogue. Confirm scholarship availability, eligibility, and deadlines on each programme website.
                  </p>
                </div>
              </div>
              
              <div className="flex gap-6">
                <div className="flex-shrink-0">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary-900 text-lg font-bold text-brand-gold">
                    2
                  </div>
                </div>
                <div>
                  <h3 className="text-xl font-bold text-gray-900 mb-2">Prepare for Tests</h3>
                  <p className="text-gray-600 leading-relaxed">
                    Review preparation guidance and use official provider resources for IELTS, TOEFL, or Duolingo English Test.
                  </p>
                </div>
              </div>
              
              <div className="flex gap-6">
                <div className="flex-shrink-0">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary-900 text-lg font-bold text-brand-gold">
                    3
                  </div>
                </div>
                <div>
                  <h3 className="text-xl font-bold text-gray-900 mb-2">Apply & Get Guidance</h3>
                  <p className="text-gray-600 leading-relaxed">
                    Submit applications through the official provider. Review Gofer Scholar&apos;s published services to see what support is currently available.
                  </p>
                </div>
              </div>
              
              <div className="flex gap-6">
                <div className="flex-shrink-0">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary-900 text-lg font-bold text-brand-gold">
                    4
                  </div>
                </div>
                <div>
                  <h3 className="text-xl font-bold text-gray-900 mb-2">Begin Your Studies</h3>
                  <p className="text-gray-600 leading-relaxed">
                    Receive admission offers, secure your visa, arrange accommodation, and start your academic journey abroad.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Consultation Services - Clear Value */}
      <section className="py-16 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid md:grid-cols-2 gap-12 items-center">
            <div>
              <h2 className="text-3xl font-bold text-gray-900 mb-4">
                Need Personalized Guidance?
              </h2>
              <p className="text-lg text-gray-600 mb-6 leading-relaxed">
                Browse current service listings to review their scope, price, and availability. Contact Gofer Scholar to confirm any details before purchasing.
              </p>
              <div className="flex flex-col sm:flex-row gap-4">
                <Link href="/services">
                  <Button variant="primary" size="lg" className="w-full sm:w-auto">
                    View Services
                  </Button>
                </Link>
                <Link href="/contact">
                  <Button variant="outline" size="lg" className="w-full sm:w-auto">
                    Contact Us
                  </Button>
                </Link>
              </div>
            </div>
            
            <div className="rounded-2xl border border-gray-200 bg-brand-light p-8">
              <h3 className="text-xl font-bold text-gray-900 mb-3">Transparent support</h3>
              <p className="leading-relaxed text-gray-700">
                Service details are shown only when published in the catalogue. Gofer Scholar does not guarantee admission, scholarships, or visa outcomes.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* FAQ - Address Common Questions */}
      <section className="bg-brand-light py-16">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8">
          <SectionHeading
            title="Frequently Asked Questions"
            centered
            className="mb-8"
          />
          
          <div className="space-y-6">
            <details className="group rounded-lg border border-gray-200 bg-white p-6 transition-colors hover:border-primary-200 focus-within:ring-4 focus-within:ring-brand-gold/25">
              <summary className="font-semibold text-gray-900 cursor-pointer list-none flex justify-between items-center focus:outline-none">
                Is Gofer Scholar free to use?
                <ArrowRight className="group-open:rotate-90 transition-transform text-primary-600" size={20} aria-hidden="true" />
              </summary>
              <p className="mt-4 text-gray-600 leading-relaxed">
                Searching for scholarships, browsing universities, and accessing exam preparation materials is free on this website. Confirm any consultation scope and fees directly with Gofer Scholar.
              </p>
            </details>
            
            <details className="group rounded-lg border border-gray-200 bg-white p-6 transition-colors hover:border-primary-200 focus-within:ring-4 focus-within:ring-brand-gold/25">
              <summary className="font-semibold text-gray-900 cursor-pointer list-none flex justify-between items-center focus:outline-none">
                Which countries can I study in?
                <ArrowRight className="group-open:rotate-90 transition-transform text-primary-600" size={20} aria-hidden="true" />
              </summary>
              <p className="mt-4 text-gray-600 leading-relaxed">
                Browse the live destination and opportunity catalogues to see which countries currently have published information.
              </p>
            </details>
            
            <details className="group rounded-lg border border-gray-200 bg-white p-6 transition-colors hover:border-primary-200 focus-within:ring-4 focus-within:ring-brand-gold/25">
              <summary className="font-semibold text-gray-900 cursor-pointer list-none flex justify-between items-center focus:outline-none">
                Do I need to take IELTS or TOEFL?
                <ArrowRight className="group-open:rotate-90 transition-transform text-primary-600" size={20} aria-hidden="true" />
              </summary>
              <p className="mt-4 text-gray-600 leading-relaxed">
                Most universities require an English proficiency test if English is not your first language. Check the specific requirements of your target universities. Some accept IELTS, TOEFL, or Duolingo English Test.
              </p>
            </details>
            
            <details className="group rounded-lg border border-gray-200 bg-white p-6 transition-colors hover:border-primary-200 focus-within:ring-4 focus-within:ring-brand-gold/25">
              <summary className="font-semibold text-gray-900 cursor-pointer list-none flex justify-between items-center focus:outline-none">
                How do I apply for scholarships?
                <ArrowRight className="group-open:rotate-90 transition-transform text-primary-600" size={20} aria-hidden="true" />
              </summary>
              <p className="mt-4 text-gray-600 leading-relaxed">
                Open each official programme website to confirm whether it currently offers a scholarship, check eligibility and deadlines, and follow that programme&apos;s application instructions.
              </p>
            </details>
            
            <details className="group rounded-lg border border-gray-200 bg-white p-6 transition-colors hover:border-primary-200 focus-within:ring-4 focus-within:ring-brand-gold/25">
              <summary className="font-semibold text-gray-900 cursor-pointer list-none flex justify-between items-center focus:outline-none">
                Can consultants guarantee admission?
                <ArrowRight className="group-open:rotate-90 transition-transform text-primary-600" size={20} aria-hidden="true" />
              </summary>
              <p className="mt-4 text-gray-600 leading-relaxed">
                No. Admission decisions are made by universities based on your qualifications. Our consultants provide guidance to strengthen your application, but cannot guarantee outcomes.
              </p>
            </details>
          </div>
        </div>
      </section>

      {/* Final CTA - Simple & Direct */}
      <section className="py-16 bg-white">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <h2 className="text-3xl font-bold text-gray-900 mb-4">
            Ready to Explore?
          </h2>
          <p className="text-lg text-gray-600 mb-8">
            Browse current official programme references, or contact Gofer Scholar with questions about the services it offers.
          </p>
          <div className="flex flex-col sm:flex-row gap-4 justify-center">
            <Link href="/opportunities">
              <Button size="lg" className="w-full sm:w-auto">
                Browse Programmes
              </Button>
            </Link>
            <Link href="/contact">
              <Button variant="outline" size="lg" className="w-full sm:w-auto">
                Contact Us
              </Button>
            </Link>
          </div>
        </div>
      </section>

      </main>
      <Footer />
    </div>
  );
}
