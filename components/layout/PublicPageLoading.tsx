import { Footer } from '@/components/layout/Footer';
import { Navigation } from '@/components/layout/Navigation';

export function PublicPageLoading({ message }: { message: string }) {
  return (
    <div className="flex min-h-screen flex-col">
      <Navigation />
      <main
        id="main-content"
        tabIndex={-1}
        className="flex flex-1 items-center justify-center bg-brand-light px-4 py-12"
      >
        <p role="status" className="text-gray-600">{message}</p>
      </main>
      <Footer />
    </div>
  );
}
