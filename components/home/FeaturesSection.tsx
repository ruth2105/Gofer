'use client';

import * as React from 'react';
import Link from 'next/link';
import {
  Search,
  Sparkles,
  Shield,
  Globe,
  TrendingUp,
  Users,
  ArrowRight,
  CheckCircle,
} from 'lucide-react';
import { Card, CardContent } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';

const features = [
  {
    icon: Search,
    title: 'Verified Opportunities',
    description: 'Browse scholarships and opportunities from 11 trusted international sources. Every listing shows its source and verification status.',
    color: 'text-blue-600',
    bg: 'bg-blue-50',
  },
  {
    icon: Sparkles,
    title: 'AI-Powered Matching',
    description: 'Get personalized recommendations based on your profile, qualifications, and goals. Our AI finds opportunities you might miss.',
    color: 'text-purple-600',
    bg: 'bg-purple-50',
  },
  {
    icon: Shield,
    title: 'Source Transparency',
    description: 'See exactly where each opportunity comes from and when it was last verified. No fake listings, no spam, just real opportunities.',
    color: 'text-green-600',
    bg: 'bg-green-50',
  },
  {
    icon: Globe,
    title: 'Global Coverage',
    description: 'Discover opportunities across 50+ countries. From Erasmus Mundus to Commonwealth scholarships, find programs worldwide.',
    color: 'text-amber-600',
    bg: 'bg-amber-50',
  },
];

const steps = [
  {
    number: '01',
    title: 'Create Your Profile',
    description: 'Tell us about your education, experience, and goals. The more complete your profile, the better your matches.',
    action: 'Create Your Profile',
    href: '/student/register',
  },
  {
    number: '02',
    title: 'Get AI Recommendations',
    description: 'Our AI analyzes your profile and suggests opportunities that match your qualifications and aspirations.',
    action: 'Learn More',
    href: '/about',
  },
  {
    number: '03',
    title: 'Apply with Confidence',
    description: 'Save opportunities, track applications, and manage documents. We help you stay organized throughout your journey.',
    action: 'Explore Features',
    href: '/scholarships',
  },
];

export const FeaturesSection: React.FC = () => {
  return (
    <section className="bg-white py-20 sm:py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        {/* Header */}
        <div className="mx-auto max-w-2xl text-center mb-16">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full bg-brand-gold/10 px-4 py-1.5">
            <TrendingUp className="h-4 w-4 text-brand-gold" />
            <span className="text-sm font-semibold text-primary-900">
              Why Choose Gofer Scholar
            </span>
          </div>
          <h2 className="text-3xl font-bold text-gray-900 sm:text-4xl mb-4">
            Your Trusted Partner for International Education
          </h2>
          <p className="text-lg text-gray-600">
            We aggregate, verify, and match opportunities from trusted sources worldwide. 
            No fake listings, no spam—just real opportunities for ambitious learners.
          </p>
        </div>

        {/* Features Grid */}
        <div className="grid gap-8 md:grid-cols-2 lg:grid-cols-4 mb-20">
          {features.map((feature) => {
            const Icon = feature.icon;
            return (
              <div
                key={feature.title}
                className="group relative"
              >
                <Card className="h-full border-2 border-transparent transition-all hover:border-brand-gold/20 hover:shadow-lg">
                  <CardContent className="p-6">
                    <div className={`mb-4 inline-flex h-12 w-12 items-center justify-center rounded-xl ${feature.bg}`}>
                      <Icon className={`h-6 w-6 ${feature.color}`} />
                    </div>
                    <h3 className="mb-2 text-lg font-semibold text-gray-900">
                      {feature.title}
                    </h3>
                    <p className="text-sm leading-relaxed text-gray-600">
                      {feature.description}
                    </p>
                  </CardContent>
                </Card>
              </div>
            );
          })}
        </div>

        {/* How It Works */}
        <div className="rounded-3xl bg-gradient-to-br from-primary-900 to-primary-800 p-8 sm:p-12">
          <div className="mx-auto max-w-3xl text-center mb-12">
            <h2 className="text-3xl font-bold text-white sm:text-4xl mb-4">
              How Gofer Scholar Works
            </h2>
            <p className="text-lg text-gray-200">
              Three simple steps to discover and apply for opportunities worldwide
            </p>
          </div>

          <div className="grid gap-8 md:grid-cols-3">
            {steps.map((step, index) => (
              <div
                key={step.number}
                className="relative"
              >
                {/* Connector Line */}
                {index < steps.length - 1 && (
                  <div className="hidden md:block absolute top-10 left-full w-full h-0.5 bg-white/20 -translate-x-1/2" />
                )}

                <div className="relative rounded-2xl bg-white/10 backdrop-blur-sm p-6 border border-white/20">
                  <div className="mb-4 inline-flex h-14 w-14 items-center justify-center rounded-full bg-brand-gold text-primary-900 text-xl font-bold">
                    {step.number}
                  </div>
                  <h3 className="mb-3 text-xl font-bold text-white">
                    {step.title}
                  </h3>
                  <p className="mb-6 text-sm leading-relaxed text-gray-200">
                    {step.description}
                  </p>
                  <Link href={step.href}>
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-white text-white hover:bg-white/10"
                      rightIcon={<ArrowRight className="h-4 w-4" />}
                    >
                      {step.action}
                    </Button>
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Trust Section */}
        <div className="mt-20">
          <Card className="border-2 border-brand-gold/20 bg-gradient-to-br from-amber-50 to-white">
            <CardContent className="p-8 sm:p-12">
              <div className="grid gap-8 lg:grid-cols-2 items-center">
                <div>
                  <div className="mb-4 inline-flex items-center gap-2 rounded-full bg-brand-gold/20 px-4 py-1.5">
                    <Shield className="h-4 w-4 text-brand-gold" />
                    <span className="text-sm font-semibold text-primary-900">
                      Transparency & Trust
                    </span>
                  </div>
                  <h2 className="text-2xl font-bold text-gray-900 sm:text-3xl mb-4">
                    Every Opportunity is Verified
                  </h2>
                  <p className="text-gray-600 mb-6 leading-relaxed">
                    We collect opportunities from official sources like DAAD, Erasmus Mundus, 
                    Commonwealth Scholarships, and trusted platforms like ReliefWeb and DevEx. 
                    Each listing shows its source, verification date, and official link.
                  </p>
                  <ul className="space-y-3">
                    {[
                      'Official source attribution for every opportunity',
                      'Last verification date clearly displayed',
                      'Direct links to official application pages',
                      'No fake listings or spam content',
                    ].map((item) => (
                      <li key={item} className="flex items-start gap-3">
                        <CheckCircle className="h-5 w-5 text-green-600 flex-shrink-0 mt-0.5" />
                        <span className="text-sm text-gray-700">{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div className="grid grid-cols-2 gap-4">
                  {[
                    { label: 'Data Sources', value: '11', icon: Globe },
                    { label: 'Countries', value: '50+', icon: MapPin },
                    { label: 'Active Users', value: 'Growing', icon: Users },
                    { label: 'Opportunities', value: 'Real-time', icon: TrendingUp },
                  ].map((stat) => {
                    const Icon = stat.icon;
                    return (
                      <div
                        key={stat.label}
                        className="rounded-xl bg-white p-6 shadow-sm border border-gray-100"
                      >
                        <Icon className="h-8 w-8 text-brand-gold mb-3" />
                        <div className="text-2xl font-bold text-gray-900 mb-1">
                          {stat.value}
                        </div>
                        <div className="text-xs text-gray-600">
                          {stat.label}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </section>
  );
};

// Missing imports for the trust section
import { MapPin } from 'lucide-react';
