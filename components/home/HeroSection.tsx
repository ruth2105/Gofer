'use client';

import * as React from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Search, ArrowRight, Sparkles, Globe, Award } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { cn } from '@/lib/utils';

export const HeroSection: React.FC = () => {
  const router = useRouter();
  const [searchQuery, setSearchQuery] = React.useState('');

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      router.push(`/global-opportunities?search=${encodeURIComponent(searchQuery.trim())}`);
    }
  };

  return (
    <section className="relative overflow-hidden bg-gradient-to-br from-primary-900 via-primary-800 to-primary-900">
      {/* Background Pattern */}
      <div className="absolute inset-0 opacity-10">
        <div className="absolute inset-0" style={{
          backgroundImage: `radial-gradient(circle at 1px 1px, white 1px, transparent 0)`,
          backgroundSize: '40px 40px'
        }} />
      </div>

      <div className="relative mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8 lg:py-28">
        <div className="grid gap-12 lg:grid-cols-2 lg:gap-16 items-center">
          {/* Left Column - Content */}
          <div className="text-center lg:text-left">
            {/* Badge */}
            <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-brand-gold/20 px-4 py-2 backdrop-blur-sm">
              <Sparkles className="h-4 w-4 text-brand-gold" />
              <span className="text-sm font-semibold text-white">
                AI-Powered Opportunity Discovery
              </span>
            </div>

            {/* Headline */}
            <h1 className="mb-6 text-4xl font-bold leading-tight text-white sm:text-5xl lg:text-6xl">
              Your Global Education Journey
              <span className="block text-brand-gold">Starts Here</span>
            </h1>

            {/* Subheadline */}
            <p className="mb-8 text-lg leading-relaxed text-gray-200 sm:text-xl">
              Discover verified scholarships, internships, and opportunities worldwide. 
              Get AI-powered recommendations tailored to your profile.
            </p>

            {/* CTA Buttons */}
            <div className="flex flex-col gap-4 sm:flex-row sm:gap-3 lg:justify-start justify-center">
              <Link href="/scholarships">
                <Button
                  size="lg"
                  className="w-full sm:w-auto bg-brand-gold text-primary-900 hover:bg-brand-gold-hover font-semibold shadow-lg"
                  rightIcon={<ArrowRight className="h-5 w-5" />}
                >
                  Explore Scholarships
                </Button>
              </Link>
              <Link href="/student/register">{/* Keep route for backend compatibility */}
                <Button
                  size="lg"
                  variant="outline"
                  className="w-full sm:w-auto border-white text-white hover:bg-white/10 font-semibold"
                >
                  Create Account
                </Button>
                  rightIcon={<Sparkles className="h-5 w-5" />}
                >
                  Create Free Account
                </Button>
              </Link>
            </div>

            {/* Trust Indicators */}
            <div className="mt-10 flex flex-wrap items-center gap-6 text-sm text-gray-300 justify-center lg:justify-start">
              <div className="flex items-center gap-2">
                <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white/10 backdrop-blur-sm">
                  <Globe className="h-5 w-5 text-brand-gold" />
                </div>
                <div>
                  <div className="font-semibold text-white">11 Sources</div>
                  <div className="text-xs">Verified globally</div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white/10 backdrop-blur-sm">
                  <Award className="h-5 w-5 text-brand-gold" />
                </div>
                <div>
                  <div className="font-semibold text-white">Real Data</div>
                  <div className="text-xs">No fake listings</div>
                </div>
              </div>
            </div>
          </div>

          {/* Right Column - Search Card */}
          <div className="mx-auto w-full max-w-xl">
            <div className="rounded-2xl border border-white/10 bg-white/5 p-6 backdrop-blur-xl shadow-2xl sm:p-8">
              <div className="mb-6">
                <h2 className="text-2xl font-bold text-white mb-2">
                  Start Your Search
                </h2>
                <p className="text-sm text-gray-300">
                  Find scholarships, internships, and opportunities worldwide
                </p>
              </div>

              {/* Search Form */}
              <form onSubmit={handleSearch} className="space-y-4">
                <div className="relative">
                  <Search className="absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-gray-400" />
                  <input
                    type="search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search scholarships, programs, countries..."
                    className={cn(
                      "w-full rounded-xl border border-gray-200 bg-white px-12 py-4",
                      "text-gray-900 placeholder:text-gray-500",
                      "focus:border-brand-gold focus:outline-none focus:ring-2 focus:ring-brand-gold/20",
                      "transition-all"
                    )}
                  />
                </div>

                <Button
                  type="submit"
                  size="lg"
                  className="w-full bg-brand-gold text-primary-900 hover:bg-brand-gold-hover font-semibold"
                  rightIcon={<ArrowRight className="h-5 w-5" />}
                >
                  Search Opportunities
                </Button>
              </form>

              {/* Quick Links */}
              <div className="mt-6 pt-6 border-t border-white/10">
                <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-3">
                  Popular Searches
                </p>
                <div className="flex flex-wrap gap-2">
                  {['Fully Funded', 'Masters Programs', 'USA', 'UK', 'Internships'].map((tag) => (
                    <Link
                      key={tag}
                      href={`/global-opportunities?search=${encodeURIComponent(tag)}`}
                      className="rounded-full bg-white/10 px-3 py-1.5 text-xs font-medium text-white hover:bg-white/20 transition-colors"
                    >
                      {tag}
                    </Link>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Wave */}
      <div className="absolute bottom-0 left-0 right-0">
        <svg
          viewBox="0 0 1440 120"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="w-full"
        >
          <path
            d="M0 120L60 110C120 100 240 80 360 70C480 60 600 60 720 65C840 70 960 80 1080 80C1200 80 1320 70 1380 65L1440 60V120H1380C1320 120 1200 120 1080 120C960 120 840 120 720 120C600 120 480 120 360 120C240 120 120 120 60 120H0Z"
            fill="white"
          />
        </svg>
      </div>
    </section>
  );
};
