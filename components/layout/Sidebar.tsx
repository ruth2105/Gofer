'use client';

import * as React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  LayoutDashboard,
  GraduationCap,
  Globe,
  Briefcase,
  Users,
  FlaskConical,
  BookmarkCheck,
  FileText,
  Building2,
  MapPin,
  Sparkles,
  TrendingUp,
  FolderOpen,
  Bell,
  User,
  Settings,
  Menu,
  X,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { BrandLogo } from './BrandLogo';

export interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string | number;
}

const dashboardNavItems: NavItem[] = [
  { label: 'Dashboard', href: '/student', icon: LayoutDashboard },
  { label: 'Scholarships', href: '/scholarships', icon: GraduationCap },
  { label: 'Global Opportunities', href: '/global-opportunities', icon: Globe },
  { label: 'Jobs', href: '/jobs', icon: Briefcase },
  { label: 'Internships', href: '/internships', icon: Users },
  { label: 'Fellowships', href: '/fellowships', icon: FlaskConical },
  { label: 'Research', href: '/research', icon: FlaskConical },
  { label: 'Saved Opportunities', href: '/student/saved-opportunities', icon: BookmarkCheck },
  { label: 'My Applications', href: '/student/applications', icon: FileText },
  { label: 'Universities', href: '/universities', icon: Building2 },
  { label: 'Study Destinations', href: '/study-abroad', icon: MapPin },
  { label: 'AI Assistant', href: '/student/ai-assistant', icon: Sparkles },
  { label: 'AI Recommendations', href: '/student/recommendations', icon: TrendingUp },
  { label: 'My Documents', href: '/student/documents', icon: FolderOpen },
];

const secondaryNavItems: NavItem[] = [
  { label: 'Notifications', href: '/notifications', icon: Bell },
  { label: 'My Profile', href: '/student/profile', icon: User },
  { label: 'Settings', href: '/student/settings', icon: Settings },
];

interface SidebarProps {
  className?: string;
}

export const Sidebar: React.FC<SidebarProps> = ({ className }) => {
  const pathname = usePathname();
  const [isCollapsed, setIsCollapsed] = React.useState(false);
  const [isMobileOpen, setIsMobileOpen] = React.useState(false);

  const isActive = (href: string) => {
    if (href === '/student') {
      return pathname === href;
    }
    return pathname.startsWith(href);
  };

  const NavLink: React.FC<{ item: NavItem }> = ({ item }) => {
    const active = isActive(item.href);
    const Icon = item.icon;

    return (
      <Link
        href={item.href}
        className={cn(
          'group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all',
          'hover:bg-primary-50 hover:text-primary-900',
          'focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-gold focus-visible:ring-offset-2',
          active
            ? 'bg-primary-900 text-white hover:bg-primary-800'
            : 'text-gray-700',
          isCollapsed && 'justify-center px-2'
        )}
        title={isCollapsed ? item.label : undefined}
      >
        <Icon
          className={cn(
            'h-5 w-5 flex-shrink-0',
            active ? 'text-white' : 'text-gray-500 group-hover:text-primary-700'
          )}
        />
        {!isCollapsed && (
          <>
            <span className="flex-1 truncate">{item.label}</span>
            {item.badge && (
              <span className="rounded-full bg-brand-gold px-2 py-0.5 text-xs font-semibold text-primary-900">
                {item.badge}
              </span>
            )}
          </>
        )}
      </Link>
    );
  };

  const SidebarContent = () => (
    <>
      {/* Logo */}
      <div className={cn('flex items-center justify-between p-4', isCollapsed && 'justify-center')}>
        <Link
          href="/student"
          className="flex items-center gap-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-gold rounded-lg"
        >
          {!isCollapsed && <BrandLogo />}
          {isCollapsed && (
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary-900 text-white font-bold text-xl">
              G
            </div>
          )}
        </Link>
        {!isCollapsed && (
          <button
            type="button"
            onClick={() => setIsCollapsed(true)}
            className="hidden lg:flex h-8 w-8 items-center justify-center rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-gold"
            aria-label="Collapse sidebar"
          >
            <ChevronLeft className="h-5 w-5" />
          </button>
        )}
      </div>

      {/* Collapsed expand button */}
      {isCollapsed && (
        <div className="hidden lg:flex justify-center px-2 pb-4">
          <button
            type="button"
            onClick={() => setIsCollapsed(false)}
            className="flex h-8 w-full items-center justify-center rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-gold"
            aria-label="Expand sidebar"
          >
            <ChevronRight className="h-5 w-5" />
          </button>
        </div>
      )}

      {/* Primary Navigation */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2">
        {!isCollapsed && (
          <div className="mb-2 px-3 text-xs font-semibold uppercase tracking-wider text-gray-500">
            Main Menu
          </div>
        )}
        {dashboardNavItems.map((item) => (
          <NavLink key={item.href} item={item} />
        ))}
      </nav>

      {/* Secondary Navigation */}
      <div className="border-t border-gray-200 p-3 space-y-1">
        {!isCollapsed && (
          <div className="mb-2 px-3 text-xs font-semibold uppercase tracking-wider text-gray-500">
            Account
          </div>
        )}
        {secondaryNavItems.map((item) => (
          <NavLink key={item.href} item={item} />
        ))}
      </div>
    </>
  );

  return (
    <>
      {/* Mobile Menu Button */}
      <button
        type="button"
        onClick={() => setIsMobileOpen(true)}
        className="lg:hidden fixed top-4 left-4 z-40 flex h-10 w-10 items-center justify-center rounded-lg bg-white border border-gray-200 text-gray-700 shadow-sm hover:bg-gray-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-gold"
        aria-label="Open menu"
      >
        <Menu className="h-5 w-5" />
      </button>

      {/* Mobile Overlay */}
      {isMobileOpen && (
        <div
          className="lg:hidden fixed inset-0 z-50 bg-black/50 backdrop-blur-sm"
          onClick={() => setIsMobileOpen(false)}
        />
      )}

      {/* Mobile Sidebar */}
      <aside
        className={cn(
          'lg:hidden fixed inset-y-0 left-0 z-50 w-72 bg-white border-r border-gray-200 transform transition-transform duration-300',
          isMobileOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="flex h-full flex-col">
          <div className="flex items-center justify-between p-4 border-b border-gray-200">
            <BrandLogo />
            <button
              type="button"
              onClick={() => setIsMobileOpen(false)}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-gold"
              aria-label="Close menu"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
          <SidebarContent />
        </div>
      </aside>

      {/* Desktop Sidebar */}
      <aside
        className={cn(
          'hidden lg:flex fixed inset-y-0 left-0 z-30 flex-col bg-white border-r border-gray-200 transition-all duration-300',
          isCollapsed ? 'w-20' : 'w-64',
          className
        )}
      >
        <SidebarContent />
      </aside>
    </>
  );
};
