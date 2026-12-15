'use client';

import { ReactNode } from 'react';
import { Card, CardContent } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';

export function AdminPanel({ children }: { children: ReactNode }) {
  return (
    <Card>
      <CardContent className="p-5 sm:p-6">{children}</CardContent>
    </Card>
  );
}

export function AdminLoading({ label }: { label: string }) {
  return <p className="py-10 text-center text-gray-600" role="status">{label}</p>;
}

export function AdminError({
  message,
  onRetry,
}: {
  message: string;
  onRetry: () => void;
}) {
  return (
    <div className="py-8 text-center" role="alert">
      <p className="text-sm text-red-700">{message}</p>
      <Button className="mt-3" variant="outline" onClick={onRetry}>Try again</Button>
    </div>
  );
}

export function AdminEmpty({ label }: { label: string }) {
  return <p className="py-10 text-center text-sm text-gray-600">{label}</p>;
}

export function AdminNotice({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-900" role="status">
      {children}
    </p>
  );
}
