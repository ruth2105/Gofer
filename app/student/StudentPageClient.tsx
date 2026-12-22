'use client';

import { useEffect, useState } from 'react';
import axios from 'axios';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Navigation } from '@/components/layout/Navigation';
import { Footer } from '@/components/layout/Footer';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Award, Bell, FileText, UserCircle, UserPlus } from 'lucide-react';
import {
  api,
  PersonalizedScholarshipResult,
  StudentProfileCompletionApiRecord,
  UserApiRecord,
} from '@/lib/api/client';
import { getApiErrorMessage } from '@/lib/api/errors';

export default function StudentPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserApiRecord | null>(null);
  const [completion, setCompletion] = useState<StudentProfileCompletionApiRecord | null>(null);
  const [matchedScholarships, setMatchedScholarships] = useState<PersonalizedScholarshipResult[]>([]);
  const [matchesError, setMatchesError] = useState('');
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [loadErrorMessage, setLoadErrorMessage] = useState('');
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    let active = true;
    api.auth.getCurrentUser()
      .then(async (profile) => {
        if (!active) return;
        if (profile.role === 'CONSULTANT') {
          router.replace('/consultant');
          return;
        }
        if (profile.role === 'ADMIN' || profile.role === 'SUPERADMIN') {
          router.replace('/admin');
          return;
        }

        const [completionStatus, matchingResponse] = await Promise.all([
          api.students.profileCompletion(),
          api.scholarships.eligibleForMe().catch((error: unknown) => {
            if (active) {
              setMatchesError(
                getApiErrorMessage(error, 'Personalized scholarships could not be loaded.')
              );
            }
            return null;
          }),
        ]);
        if (!active) return;

        setUser(profile);
        setCompletion(completionStatus);
        if (matchingResponse) setMatchedScholarships(matchingResponse.results);
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (axios.isAxiosError(error) && error.response?.status === 401) {
          router.replace('/student/login');
        } else {
          setLoadError(true);
          setLoadErrorMessage(getApiErrorMessage(error, 'Your account or profile progress could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [router]);

  const handleLogout = async () => {
    setLoggingOut(true);
    try {
      await api.auth.logout();
    } finally {
      router.replace('/student/login');
    }
  };

  const recommendedScholarships = matchedScholarships
    .filter(({ match }) => match.status !== 'NOT_ELIGIBLE')
    .sort((left, right) => {
      const leftStatusOrder = left.match.status === 'ELIGIBLE' ? 0 : 1;
      const rightStatusOrder = right.match.status === 'ELIGIBLE' ? 0 : 1;
      return leftStatusOrder - rightStatusOrder
        || right.match.match_percentage - left.match.match_percentage;
    })
    .slice(0, 3);

  if (loading) {
    return (
      <div className="min-h-screen flex flex-col">
        <Navigation />
        <main id="main-content" tabIndex={-1} className="flex-1 flex items-center justify-center">
          <p className="text-gray-600" role="status">Checking your session…</p>
        </main>
        <Footer />
      </div>
    );
  }

  if (loadError || !user) {
    return (
      <div className="min-h-screen flex flex-col">
        <Navigation />
        <main id="main-content" tabIndex={-1} className="flex-1 flex items-center justify-center px-4">
          <div className="text-center" role="alert">
            <h1 className="mb-3 text-2xl font-bold text-gray-900">Student dashboard unavailable</h1>
            <p className="mb-5 text-gray-600">
              {loadErrorMessage || 'Your account or profile progress could not be loaded.'}
            </p>
            <Button variant="primary" onClick={() => window.location.reload()}>Try Again</Button>
          </div>
        </main>
        <Footer />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <Navigation />
      
      <main id="main-content" tabIndex={-1} className="flex-1 bg-gray-50 py-12">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-10 flex flex-wrap items-start justify-between gap-5 rounded-2xl bg-brand-navy p-6 text-white shadow-sm sm:p-8">
            <div className="flex items-start gap-4">
              <div className="rounded-xl bg-white/10 p-3 text-brand-gold">
                <UserCircle size={34} aria-hidden="true" />
              </div>
              <div>
                <p className="text-sm font-semibold uppercase tracking-wide text-brand-gold">Student dashboard</p>
                <h1 className="mt-1 text-3xl font-bold">
                  Welcome back{user.first_name ? `, ${user.first_name}` : ''}
                </h1>
                <p className="mt-2 text-sm text-gray-200">{user.email}</p>
              </div>
            </div>
            <Button
              variant="outline"
              size="sm"
              className="border-white/50 text-white hover:bg-white/10"
              isLoading={loggingOut}
              onClick={handleLogout}
            >
              Sign Out
            </Button>
          </div>

          <div className="mb-10 grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(18rem,1fr)]">
            <section className="rounded-2xl border border-gray-200 bg-white p-6 shadow-sm" aria-labelledby="profile-progress-heading">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="text-sm font-medium uppercase tracking-wide text-primary-700">Profile progress</p>
                <h2 id="profile-progress-heading" className="mt-1 text-xl font-bold text-gray-900">
                  Your profile is {Math.round(completion?.percentage ?? 0)}% complete
                </h2>
              </div>
              <div className="text-right text-sm font-semibold text-primary-800">
                {Math.round(completion?.percentage ?? 0)}%
              </div>
            </div>
            <div className="mt-4 h-3 overflow-hidden rounded-full bg-gray-200">
              <div
                className="h-full rounded-full bg-gradient-to-r from-primary-600 to-brand-gold transition-all duration-300"
                style={{ width: `${Math.min(100, Math.max(0, completion?.percentage ?? 0))}%` }}
              />
            </div>
            {completion?.missing_fields && completion.missing_fields.length > 0 && (
              <p className="mt-3 text-sm text-gray-600">
                Still to add: {completion.missing_fields.map((field) => field.replaceAll('_', ' ')).join(', ')}.
              </p>
            )}
              <Link href="/student/profile" className="mt-4 inline-flex font-semibold text-primary-700 underline underline-offset-4 hover:text-primary-900">
                {completion?.missing_fields.length ? 'Complete your profile' : 'Review your profile'}
              </Link>
            </section>
            <section className="rounded-2xl border border-brand-gold/40 bg-brand-gold/10 p-6" aria-labelledby="next-step-heading">
              <p className="text-sm font-semibold uppercase tracking-wide text-primary-800">Your next step</p>
              <h2 id="next-step-heading" className="mt-2 text-xl font-bold text-gray-900">
                Explore matches and save opportunities
              </h2>
              <p className="mt-2 text-sm leading-6 text-gray-700">
                Recommendations use the profile details you provide. Confirm requirements on the official provider page.
              </p>
              <Link
                href="/student/scholarships"
                className="mt-4 inline-flex min-h-10 items-center justify-center rounded-md bg-brand-navy px-4 py-2 text-sm font-semibold text-white hover:bg-primary-800"
              >
                Open For You
              </Link>
            </section>
          </div>

          <section className="mb-10" aria-labelledby="recommended-scholarships-heading">
            <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <p className="text-sm font-semibold uppercase tracking-wide text-primary-700">
                  Based on your profile
                </p>
                <h2 id="recommended-scholarships-heading" className="mt-1 text-2xl font-bold text-gray-900">
                  Recommended scholarships
                </h2>
                <p className="mt-1 text-sm text-gray-600">
                  Current opportunities ranked against your profile and eligibility details.
                </p>
              </div>
              <Link
                href="/student/scholarships"
                className="font-semibold text-primary-700 underline underline-offset-4 hover:text-primary-900"
              >
                View all matches
              </Link>
            </div>

            {matchesError ? (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900" role="alert">
                {matchesError}
                <Link href="/student/scholarships" className="ml-1 font-semibold underline">
                  Open scholarship matches
                </Link>
              </div>
            ) : recommendedScholarships.length > 0 ? (
              <div className="grid gap-4 md:grid-cols-3">
                {recommendedScholarships.map(({ scholarship, match }) => (
                  <Card key={scholarship.id} className="h-full">
                    <CardHeader>
                      <div className="mb-2 flex flex-wrap items-center gap-2">
                        <span className={`rounded-full px-3 py-1 text-xs font-semibold ${
                          match.status === 'ELIGIBLE'
                            ? 'bg-green-100 text-green-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}>
                          {match.status === 'ELIGIBLE' ? 'Eligible' : 'Needs verification'}
                        </span>
                        <span className="text-xs font-medium text-gray-600">
                          {match.match_percentage}% match
                        </span>
                      </div>
                      <CardTitle className="text-lg">{scholarship.name}</CardTitle>
                      <CardDescription>{scholarship.provider}</CardDescription>
                    </CardHeader>
                    <CardContent>
                      <p className="mb-4 line-clamp-3 text-sm text-gray-600">
                        {scholarship.short_description || scholarship.description || 'View the details and requirements for this scholarship.'}
                      </p>
                      <Link
                        href={`/scholarships/${scholarship.slug}`}
                        className="font-semibold text-primary-700 underline underline-offset-4 hover:text-primary-900"
                      >
                        View scholarship
                      </Link>
                    </CardContent>
                  </Card>
                ))}
              </div>
            ) : (
              <div className="rounded-xl border border-gray-200 bg-white p-5 text-sm text-gray-600">
                No current published scholarships are available to match against your profile yet.
                <Link href="/scholarships" className="ml-1 font-semibold text-primary-700 underline">
                  Browse all scholarships
                </Link>
              </div>
            )}
          </section>

          <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
            <Card className="h-full">
              <CardHeader>
                <UserCircle className="mb-3 text-primary-600" size={36} />
                <CardTitle>Account Profile</CardTitle>
                <CardDescription>
                  {user.full_name || user.email}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm text-gray-600">
                <p>{user.email}</p>
                {user.phone_number && <p>{user.phone_number}</p>}
                <Link href="/student/profile" className="inline-block pt-2 font-semibold text-primary-700 hover:underline">
                  Edit student profile
                </Link>
              </CardContent>
            </Card>

            <Card className="h-full">
              <CardHeader>
                <UserPlus className="mb-3 text-primary-600" size={36} />
                <CardTitle>Explore Opportunities</CardTitle>
                <CardDescription>
                  Search verified jobs, internships, fellowships, grants, training, and other listings.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Link href="/opportunities">
                  <Button variant="secondary" className="w-full">
                    Browse Opportunities
                  </Button>
                </Link>
              </CardContent>
            </Card>
            <Card className="h-full">
              <CardHeader>
                <Bell className="mb-3 text-primary-600" size={36} />
                <CardTitle>Notifications</CardTitle>
                <CardDescription>See consultation and application updates.</CardDescription>
              </CardHeader>
              <CardContent>
                <Link href="/notifications">
                  <Button variant="secondary" className="w-full">View Notifications</Button>
                </Link>
              </CardContent>
            </Card>

            <Card className="h-full">
              <CardHeader>
                <Award className="mb-3 text-primary-600" size={36} />
                <CardTitle>Scholarships Matched for You</CardTitle>
                <CardDescription>
                  Check scholarship eligibility against your nationality,
                  education level, GPA, and academic interests.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Link
                  href="/student/scholarships"
                  className="inline-flex min-h-10 w-full items-center justify-center rounded-md bg-brand-gold px-5 py-2.5 text-base font-medium text-brand-navy transition-colors hover:bg-brand-gold-hover focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold/40"
                >
                  View My Matches
                </Link>
              </CardContent>
            </Card>

            <Card className="h-full">
              <CardHeader>
                <FileText className="mb-3 text-primary-600" size={36} />
                <CardTitle>Application Tracker</CardTitle>
                <CardDescription>
                  Keep a private record of your university and scholarship applications.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Link href="/student/applications">
                  <Button variant="secondary" className="w-full">
                    Track Applications
                  </Button>
                </Link>
              </CardContent>
            </Card>
            <Card className="h-full">
              <CardHeader>
                <UserPlus className="mx-auto mb-3 text-primary-600" size={48} />
                <CardTitle>Consultant Support</CardTitle>
                <CardDescription>Request a session with a verified consultant and track confirmations.</CardDescription>
              </CardHeader>
              <CardContent>
                <Link href="/student/consultations">
                  <Button variant="secondary" className="w-full">Manage Consultations</Button>
                </Link>
              </CardContent>
            </Card>
          </div>

          <div className="mt-10 rounded-2xl border border-gray-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-bold text-gray-900">Explore Gofer Scholar</h2>
            <p className="mt-1 text-sm text-gray-600">Open the existing destination and student-support pages.</p>
            <div className="mt-4 flex flex-wrap gap-3">
              <Link href="/study-abroad" className="rounded-lg border border-gray-200 px-4 py-2 text-sm font-semibold text-primary-800 hover:border-brand-gold">
                Study abroad
              </Link>
              <Link href="/services" className="rounded-lg border border-gray-200 px-4 py-2 text-sm font-semibold text-primary-800 hover:border-brand-gold">
                Student services
              </Link>
              <Link href="/student/profile" className="rounded-lg border border-gray-200 px-4 py-2 text-sm font-semibold text-primary-800 hover:border-brand-gold">
                Documents and profile
              </Link>
              <Link href="/student/consultations" className="rounded-lg border border-gray-200 px-4 py-2 text-sm font-semibold text-primary-800 hover:border-brand-gold">
                Consultant sessions
              </Link>
            </div>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}
