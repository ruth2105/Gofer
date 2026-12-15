'use client';

import { AdminActivityPanel } from './AdminActivityPanel';
import { AdminConsultationPanel } from './AdminConsultationPanel';
import { AdminOpportunityPanel } from './AdminOpportunityPanel';
import { AdminReportPanel } from './AdminReportPanel';
import { AdminServicePanel } from './AdminServicePanel';
import { AdminSourcePanel } from './AdminSourcePanel';
import { AdminTelegramSubmissionsPanel } from './AdminTelegramSubmissionsPanel';
import { AdminUserPanel } from './AdminUserPanel';

export type AdminSection =
  | 'overview'
  | 'opportunities'
  | 'sources'
  | 'telegram'
  | 'users'
  | 'services'
  | 'consultations'
  | 'reports'
  | 'activity';

export const ADMIN_SECTIONS: Array<{ id: AdminSection; label: string; superadminOnly?: boolean }> = [
  { id: 'overview', label: 'Overview' },
  { id: 'opportunities', label: 'Opportunities' },
  { id: 'sources', label: 'Sources & collection' },
  { id: 'telegram', label: 'Telegram submissions' },
  { id: 'users', label: 'Accounts' },
  { id: 'services', label: 'Services' },
  { id: 'consultations', label: 'Consultations' },
  { id: 'reports', label: 'Reports' },
  { id: 'activity', label: 'Activity log', superadminOnly: true },
];

export function AdminManagementPanel({
  section,
  isSuperadmin,
}: {
  section: AdminSection;
  isSuperadmin: boolean;
}) {
  switch (section) {
    case 'opportunities':
      return <AdminOpportunityPanel />;
    case 'sources':
      return <AdminSourcePanel />;
    case 'telegram':
      return <AdminTelegramSubmissionsPanel />;
    case 'users':
      return <AdminUserPanel isSuperadmin={isSuperadmin} />;
    case 'services':
      return <AdminServicePanel />;
    case 'consultations':
      return <AdminConsultationPanel />;
    case 'reports':
      return <AdminReportPanel />;
    case 'activity':
      return isSuperadmin ? <AdminActivityPanel /> : null;
    case 'overview':
      return null;
  }
}
