'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { Navigation } from '@/components/layout/Navigation';
import { Footer } from '@/components/layout/Footer';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Briefcase, Search } from 'lucide-react';
import { getServices } from '@/lib/api/catalogues';
import { ServiceApiRecord } from '@/lib/api/client';
import { FeedbackState } from '@/components/ui/FeedbackState';
import { getApiErrorMessage } from '@/lib/api/errors';

const SERVICE_CATEGORIES = [
  ['CONSULTATION', 'Consultation'],
  ['APPLICATION', 'Application assistance'],
  ['DOCUMENT', 'Document preparation'],
  ['VISA', 'Visa assistance'],
  ['SCHOLARSHIP', 'Scholarship search'],
  ['ESSAY', 'Essay support'],
  ['INTERVIEW', 'Interview preparation'],
  ['OTHER', 'Other services'],
] as const;

export default function ServicesPage() {
  const [services, setServices] = useState<ServiceApiRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [loadErrorMessage, setLoadErrorMessage] = useState('');
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    let active = true;
    getServices()
      .then((items) => {
        if (active) setServices(items);
      })
      .catch((error: unknown) => {
        if (active) {
          setLoadError(true);
          setLoadErrorMessage(getApiErrorMessage(error, 'Services could not be loaded.'));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [retryCount]);

  const filteredServices = useMemo(() => {
    const search = query.trim().toLocaleLowerCase();
    return services.filter((service) => {
      const matchesSearch = !search
        || `${service.title} ${service.short_description} ${service.description} ${service.category}`
          .toLocaleLowerCase()
          .includes(search);
      return matchesSearch && (!category || service.category === category);
    });
  }, [services, query, category]);

  return (
    <div className="min-h-screen flex flex-col">
      <Navigation />

      <section className="bg-brand-navy py-16 text-white">
        <div className="mx-auto max-w-7xl px-4 text-center sm:px-6 lg:px-8">
          <Briefcase className="mx-auto mb-4 text-brand-gold" size={48} aria-hidden="true" />
          <p className="mb-2 text-sm font-semibold uppercase tracking-wide text-brand-gold">Student support</p>
          <h1 className="mb-4 text-4xl font-bold md:text-5xl">Services</h1>
          <p className="mx-auto max-w-2xl text-xl text-gray-200">
            Explore currently published support services from Gofer Scholar.
          </p>
        </div>
      </section>

      <main className="flex-1 bg-gray-50 py-12">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-8 grid max-w-3xl gap-4 sm:grid-cols-[minmax(0,1fr)_16rem] sm:items-end">
            <div>
              <label htmlFor="service-search" className="mb-2 block text-sm font-medium text-gray-700">
                Search services
              </label>
              <div className="relative">
                <Search size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" aria-hidden="true" />
                <input
                  id="service-search"
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Service or keyword"
                  className="w-full rounded-lg border border-gray-300 bg-white py-3 pl-10 pr-4 text-gray-900 shadow-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-600"
                />
              </div>
            </div>
            <div>
              <label htmlFor="service-category" className="mb-2 block text-sm font-medium text-gray-700">
                Filter by category
              </label>
              <select
                id="service-category"
                value={category}
                onChange={(event) => setCategory(event.target.value)}
                className="w-full rounded-lg border border-gray-300 bg-white px-4 py-3 text-gray-900 shadow-sm focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-600"
              >
                <option value="">All categories</option>
                {SERVICE_CATEGORIES.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </div>
          </div>

          {loading ? (
            <p className="py-12 text-center text-gray-600" role="status">Loading services…</p>
          ) : loadError ? (
            <div className="py-12 text-center" role="alert">
              <p className="mb-4 text-gray-700">{loadErrorMessage}</p>
              <Button
                variant="primary"
                onClick={() => {
                  setLoading(true);
                  setLoadError(false);
                  setLoadErrorMessage('');
                  setRetryCount((count) => count + 1);
                }}
              >
                Try Again
              </Button>
            </div>
          ) : filteredServices.length === 0 ? (
            <FeedbackState
              variant="empty"
              title={services.length === 0 ? 'No services are published yet' : 'No services match your search'}
              description={services.length === 0
                ? 'The service catalogue is connected, but no current offerings are available. Contact Gofer Scholar to ask what is currently offered.'
                : 'Try a different service name, category, or keyword.'}
            />
          ) : (
            <>
              <p className="mb-4 text-sm text-gray-600" aria-live="polite">
                Showing {filteredServices.length} of {services.length} published services
              </p>
              <div className="grid gap-6 md:grid-cols-2">
                {filteredServices.map((service) => (
                  <Card key={service.id} hover>
                    <CardHeader>
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <CardTitle>{service.title}</CardTitle>
                          <CardDescription className="mt-1">
                            {service.category.replaceAll('_', ' ').toLocaleLowerCase()}
                          </CardDescription>
                        </div>
                        {service.is_featured && (
                          <span className="rounded-full bg-teal-100 px-3 py-1 text-xs font-medium text-teal-900">
                            Featured
                          </span>
                        )}
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <p className="text-sm leading-6 text-gray-700">
                        {service.short_description || service.description}
                      </p>
                      <dl className="grid grid-cols-2 gap-4 text-sm">
                        <div>
                          <dt className="text-gray-500">Price</dt>
                          <dd className="font-medium text-gray-900">
                            {service.currency} {Number(service.price).toLocaleString('en-US', {
                              minimumFractionDigits: 2,
                              maximumFractionDigits: 2,
                            })}
                          </dd>
                        </div>
                        {service.duration && (
                          <div>
                            <dt className="text-gray-500">Duration</dt>
                            <dd className="font-medium text-gray-900">{service.duration}</dd>
                          </div>
                        )}
                      </dl>
                      <Link
                        href={`/services/${service.slug}`}
                        className="inline-flex font-medium text-primary-700 hover:underline"
                      >
                        View details <span aria-hidden="true" className="ml-1">→</span>
                      </Link>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </>
          )}

          <p className="mt-8 text-sm text-gray-600">
            Confirm availability and terms before purchasing. No admission, scholarship, or visa outcome is guaranteed.
          </p>
          <Link href="/contact" className="mt-6 inline-block font-semibold text-primary-700 hover:underline">
            Contact us about services
          </Link>
        </div>
      </main>

      <Footer />
    </div>
  );
}
