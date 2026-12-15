import { Suspense } from 'react';
import { Footer } from '@/components/layout/Footer';
import { Navigation } from '@/components/layout/Navigation';
import OpportunitiesPage from './OpportunitiesPage';

async function SearchableOpportunities({
  searchParams,
}: {
  searchParams: Promise<{ search?: string | string[] }>;
}) {
  const search = (await searchParams).search;
  const initialSearch = Array.isArray(search) ? search[0] ?? '' : search ?? '';

  return <OpportunitiesPage initialSearch={initialSearch} />;
}

export default function Page({
  searchParams,
}: {
  searchParams: Promise<{ search?: string | string[] }>;
}) {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen flex-col">
          <Navigation />
          <main id="main-content" className="flex flex-1 items-center justify-center" role="status">
            Loading opportunities…
          </main>
          <Footer />
        </div>
      }
    >
      <SearchableOpportunities searchParams={searchParams} />
    </Suspense>
  );
}
