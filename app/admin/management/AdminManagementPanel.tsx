'use client';

import { AdminActivityPanel } from './AdminActivityPanel';
import { AdminConsultationPanel } from './AdminConsultationPanel';
import { AdminDestinationPanel } from './AdminDestinationPanel';
import { AdminApplicationPanel } from './AdminApplicationPanel';
import { AdminOpportunityPanel } from './AdminOpportunityPanel';
import { AdminReportPanel } from './AdminReportPanel';
import { AdminScholarshipPanel } from './AdminScholarshipPanel';
import { AdminServicePanel } from './AdminServicePanel';
import { AdminSourcePanel } from './AdminSourcePanel';
import { AdminTelegramSubmissionsPanel } from './AdminTelegramSubmissionsPanel';
import { AdminUserPanel } from './AdminUserPanel';
import { AdminUniversityPanel } from './AdminUniversityPanel';

export type AdminSection =
  | 'overview'
  | 'opportunities'
  | 'scholarships'
  | 'universities'
  | 'destinations'
  | 'sources'
  | 'telegram'
  | 'applications'
  | 'users'
  | 'services'
  | 'consultations'
  | 'reports'
  | 'activity';

export const ADMIN_SECTIONS: Array<{ id: AdminSection; label: string; superadminOnly?: boolean }> = [
  { id: 'overview', label: 'Overview' },
  { id: 'opportunities', label: 'Opportunities' },
  { id: 'scholarships', label: 'Scholarships' },
  { id: 'universities', label: 'Universities' },
  { id: 'destinations', label: 'Destinations' },
  { id: 'sources', label: 'Sources & collection' },
  { id: 'telegram', label: 'Telegram submissions' },
  { id: 'applications', label: 'Applications' },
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
    case 'scholarships':
      return <AdminScholarshipPanel />;
    case 'universities':
      return <AdminUniversityPanel />;
    case 'destinations':
      return <AdminDestinationPanel />;
    case 'sources':
      return <AdminSourcePanel />;
    case 'telegram':
      return <AdminTelegramSubmissionsPanel />;
    case 'applications':
      return <AdminApplicationPanel />;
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
