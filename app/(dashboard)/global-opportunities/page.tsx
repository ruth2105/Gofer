'use client';

import { useState, useEffect } from 'react';
import { api } from '@/lib/api/client';
import type {
  ScholarshipApiRecord,
  OpportunityApiRecord,
  SavedOpportunityApiRecord,
} from '@/lib/api/client';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Badge } from '@/components/ui/Badge';
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/Tabs';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/Select';
import { Bookmark, BookmarkCheck, ExternalLink, Calendar, MapPin, Award, Briefcase, GraduationCap, Search, Filter, Loader2 } from 'lucide-react';
import Link from 'next/link';
import { useToast, ToastContainer } from '@/components/ui/Toast';

type UnifiedItem = {
  id: string;
  slug: string;
  title: string;
  organization?: string;
  provider?: string;
  description: string;
  deadline?: string | null;
  location?: string;
  country?: string | null;
  country_name?: string;
  type: 'scholarship' | 'opportunity';
  category?: string;
  level?: string;
  degree_level?: string;
  funding_amount?: string;
  compensation_status?: string;
  verification_status?: string;
  status: string;
  is_verified?: boolean;
  source_url?: string;
  official_url?: string;
};

export default function GlobalOpportunitiesPage() {
  const { addToast, toasts, removeToast } = useToast();
  const [activeTab, setActiveTab] = useState<'all' | 'scholarships' | 'opportunities'>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [country, setCountry] = useState('');
  const [level, setLevel] = useState('');
  const [category, setCategory] = useState('');
  const [fundingType, setFundingType] = useState('');
  const [sortBy, setSortBy] = useState('newest');
  const [currentPage, setCurrentPage] = useState(1);
  
  const [items, setItems] = useState<UnifiedItem[]>([]);
  const [savedItems, setSavedItems] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);
  const [totalCount, setTotalCount] = useState(0);
  const [hasMore, setHasMore] = useState(false);

  // Fetch data
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    const fetchData = async () => {
      setLoading(true);
      try {
        const promises: Promise<unknown>[] = [];
        
        // Determine ordering parameter
        let ordering = '-created_at'; // newest by default
        if (sortBy === 'deadline') {
          ordering = 'deadline';
        } else if (sortBy === 'relevance') {
          ordering = '-match_score';
        }

        // Build filter params
        const baseParams = {
          page: currentPage,
          search: searchQuery || undefined,
          ordering,
        };

        if (activeTab === 'all' || activeTab === 'scholarships') {
          promises.push(
            api.scholarships.list({
              ...baseParams,
              country: country || undefined,
              level: level || undefined,
              funding_type: fundingType || undefined,
            })
          );
        } else {
          promises.push(Promise.resolve({ results: [], count: 0 }));
        }

        if (activeTab === 'all' || activeTab === 'opportunities') {
          promises.push(
            api.opportunities.list({
              ...baseParams,
              country: country || undefined,
              level: (level || undefined) as any,
              category: (category || undefined) as any,
            })
          );
        } else {
          promises.push(Promise.resolve({ opportunities: [], count: 0 }));
        }

        // Fetch saved opportunities
        promises.push(api.applications.savedOpportunities.list());

        const [scholarshipsRes, opportunitiesRes, savedRes] = await Promise.all(promises) as [
          { results: ScholarshipApiRecord[]; count: number },
          { opportunities?: OpportunityApiRecord[]; results?: OpportunityApiRecord[]; count: number },
          { results: SavedOpportunityApiRecord[] }
        ];

        // Parse scholarships
        const scholarships: UnifiedItem[] = (scholarshipsRes.results || []).map((s: ScholarshipApiRecord) => ({
          id: s.id,
          slug: s.slug,
          title: s.name,
          provider: s.provider,
          description: s.description || s.short_description || '',
          deadline: s.application_deadline,
          country: s.country,
          country_name: s.country,
          type: 'scholarship' as const,
          degree_level: s.level,
          funding_amount: s.amount,
          verification_status: s.status,
          status: s.status,
          is_verified: s.is_published,
          official_url: s.website_url,
        }));

        // Parse opportunities - handle both .opportunities and .results fields
        const opportunitiesList = opportunitiesRes.opportunities || opportunitiesRes.results || [];
        const opportunities: UnifiedItem[] = opportunitiesList.map((o: OpportunityApiRecord) => ({
          id: o.id,
          slug: o.slug,
          title: o.title,
          organization: o.organization,
          description: o.description || '',
          deadline: o.application_deadline,
          location: o.location,
          country: o.country,
          type: 'opportunity' as const,
          category: o.category,
          level: o.level,
          compensation_status: o.compensation_status,
          verification_status: o.status,
          status: o.status,
          source_url: o.official_website,
        }));

        // Combine and filter to only show approved/published items
        const combined = [...scholarships, ...opportunities].filter(
          item => item.status === 'ACTIVE' || item.status === 'OPEN' || item.status === 'active' || item.status === 'published'
        );

        setItems(combined);
        setTotalCount(scholarshipsRes.count + (opportunitiesRes.count || opportunitiesList.length));
        setHasMore(
          ((scholarshipsRes as any).next !== null) || 
          ((opportunitiesRes as any).next !== null)
        );

        // Build saved items set
        const savedSet = new Set<string>();
        (savedRes.results || []).forEach((item: SavedOpportunityApiRecord) => {
          savedSet.add((item as any).opportunity);
        });
        setSavedItems(savedSet);
      } catch (error) {
        console.error('Error fetching opportunities:', error);
        addToast({
          title: 'Error loading opportunities',
          description: 'Failed to fetch opportunities. Please try again.',
          variant: 'error',
        });
      } finally {
        setLoading(false);
      }
    };

    fetchData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab, searchQuery, country, level, category, fundingType, sortBy, currentPage]);

  // Handle save/unsave
  const handleToggleSave = async (item: UnifiedItem) => {
    if (item.type !== 'opportunity') return; // Only opportunities can be saved currently
    
    try {
      if (savedItems.has(item.id)) {
        // Find the saved opportunity record
        const savedList = await api.applications.savedOpportunities.list();
        const savedRecord = savedList.results.find((s: SavedOpportunityApiRecord) => s.opportunity === item.id);
        if (savedRecord) {
          await api.applications.savedOpportunities.remove(savedRecord.id);
          setSavedItems(prev => {
            const next = new Set(prev);
            next.delete(item.id);
            return next;
          });
          addToast({
            title: 'Opportunity removed',
            description: 'Removed from your saved opportunities.',
            variant: 'success',
          });
        }
      } else {
        await api.applications.savedOpportunities.create(item.id);
        setSavedItems(prev => new Set(prev).add(item.id));
        addToast({
          title: 'Opportunity saved',
          description: 'Added to your saved opportunities.',
          variant: 'success',
        });
      }
    } catch (error) {
      console.error('Error toggling save:', error);
      addToast({
        title: 'Error saving opportunity',
        description: 'Failed to save opportunity. Please try again.',
        variant: 'error',
      });
    }
  };

  const getVerificationBadge = (item: UnifiedItem) => {
    if (item.is_verified) {
      return <Badge variant="default" className="bg-green-500">Verified</Badge>;
    }
    if (item.verification_status === 'verified') {
      return <Badge variant="default" className="bg-green-500">Verified</Badge>;
    }
    if (item.verification_status === 'pending') {
      return <Badge variant="warning">Pending Review</Badge>;
    }
    return <Badge variant="default">Curated</Badge>;
  };

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="text-4xl font-bold mb-2">Global Opportunities</h1>
        <p className="text-muted-foreground">
          Discover scholarships, fellowships, internships, and research opportunities from around the world
        </p>
      </div>

      {/* Filters */}
      <Card className="mb-6">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Filter className="h-5 w-5" />
            Filters
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Search */}
          <div className="relative">
            <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search opportunities..."
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setCurrentPage(1);
              }}
              className="pl-10"
            />
          </div>

          {/* Filters Row */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <Select value={country} onValueChange={(val) => { setCountry(val); setCurrentPage(1); }}>
              <SelectTrigger>
                <SelectValue placeholder="Country" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="">All Countries</SelectItem>
                <SelectItem value="US">United States</SelectItem>
                <SelectItem value="GB">United Kingdom</SelectItem>
                <SelectItem value="CA">Canada</SelectItem>
                <SelectItem value="AU">Australia</SelectItem>
                <SelectItem value="DE">Germany</SelectItem>
              </SelectContent>
            </Select>

            <Select value={level} onValueChange={(val) => { setLevel(val); setCurrentPage(1); }}>
              <SelectTrigger>
                <SelectValue placeholder="Level" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="">All Levels</SelectItem>
                <SelectItem value="UNDERGRADUATE">Undergraduate</SelectItem>
                <SelectItem value="MASTERS">Master&apos;s</SelectItem>
                <SelectItem value="DOCTORAL">Doctoral</SelectItem>
                <SelectItem value="POSTDOCTORAL">Postdoctoral</SelectItem>
              </SelectContent>
            </Select>

            {activeTab === 'opportunities' && (
              <Select value={category} onValueChange={(val) => { setCategory(val); setCurrentPage(1); }}>
                <SelectTrigger>
                  <SelectValue placeholder="Category" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="">All Categories</SelectItem>
                  <SelectItem value="INTERNSHIP">Internship</SelectItem>
                  <SelectItem value="FELLOWSHIP">Fellowship</SelectItem>
                  <SelectItem value="RESEARCH">Research</SelectItem>
                  <SelectItem value="VOLUNTEER">Volunteer</SelectItem>
                  <SelectItem value="JOB">Job</SelectItem>
                  <SelectItem value="GRANT">Grant</SelectItem>
                </SelectContent>
              </Select>
            )}

            {activeTab === 'scholarships' && (
              <Select value={fundingType} onValueChange={(val) => { setFundingType(val); setCurrentPage(1); }}>
                <SelectTrigger>
                  <SelectValue placeholder="Funding Type" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="">All Types</SelectItem>
                  <SelectItem value="FULL">Full Funding</SelectItem>
                  <SelectItem value="PARTIAL">Partial Funding</SelectItem>
                  <SelectItem value="TUITION_ONLY">Tuition Only</SelectItem>
                </SelectContent>
              </Select>
            )}

            <Select value={sortBy} onValueChange={setSortBy}>
              <SelectTrigger>
                <SelectValue placeholder="Sort by" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="newest">Newest</SelectItem>
                <SelectItem value="deadline">Deadline</SelectItem>
                <SelectItem value="relevance">Relevance</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Category Tabs */}
      <Tabs value={activeTab} onValueChange={(val) => { setActiveTab(val as 'all' | 'scholarships' | 'opportunities'); setCurrentPage(1); }} className="mb-6">
        <TabsList className="grid w-full grid-cols-3 h-auto">
          <TabsTrigger value="all" className="text-xs sm:text-sm">All ({totalCount})</TabsTrigger>
          <TabsTrigger value="scholarships" className="text-xs sm:text-sm">Scholarships</TabsTrigger>
          <TabsTrigger value="opportunities" className="text-xs sm:text-sm">Opportunities</TabsTrigger>
        </TabsList>
      </Tabs>

      {/* Results */}
      {loading ? (
        <div className="flex justify-center items-center py-12">
          <Loader2 className="h-8 w-8 animate-spin" />
        </div>
      ) : items.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            No opportunities found. Try adjusting your filters.
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="grid gap-4 mb-6">
            {items.map((item) => (
              <Card key={`${item.type}-${item.id}`} className="hover:shadow-lg transition-shadow">
                <CardHeader>
                  <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2 mb-2">
                        {item.type === 'scholarship' ? (
                          <GraduationCap className="h-5 w-5 text-blue-500" />
                        ) : (
                          <Briefcase className="h-5 w-5 text-purple-500" />
                        )}
                        <Badge variant="default">
                          {item.type === 'scholarship' ? 'Scholarship' : item.category || 'Opportunity'}
                        </Badge>
                        {getVerificationBadge(item)}
                      </div>
                      <CardTitle className="text-lg sm:text-xl mb-1">
                        <Link
                          href={item.type === 'scholarship' ? `/scholarships/${item.slug}` : `/opportunities/${item.slug}`}
                          className="hover:underline break-words"
                        >
                          {item.title}
                        </Link>
                      </CardTitle>
                      <CardDescription className="break-words">
                        {item.provider || item.organization}
                      </CardDescription>
                    </div>
                    {item.type === 'opportunity' && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleToggleSave(item)}
                        className="flex-shrink-0"
                      >
                        {savedItems.has(item.id) ? (
                          <BookmarkCheck className="h-5 w-5 text-primary" />
                        ) : (
                          <Bookmark className="h-5 w-5" />
                        )}
                      </Button>
                    )}
                  </div>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-muted-foreground mb-4 line-clamp-2">
                    {item.description}
                  </p>
                  <div className="flex flex-wrap gap-3 sm:gap-4 text-sm">
                    {(item.country_name || item.location) && (
                      <div className="flex items-center gap-1">
                        <MapPin className="h-4 w-4" />
                        <span>{item.country_name || item.location}</span>
                      </div>
                    )}
                    {item.deadline && (
                      <div className="flex items-center gap-1">
                        <Calendar className="h-4 w-4" />
                        <span>Deadline: {new Date(item.deadline).toLocaleDateString()}</span>
                      </div>
                    )}
                    {(item.degree_level || item.level) && (
                      <div className="flex items-center gap-1">
                        <Award className="h-4 w-4" />
                        <span>{item.degree_level || item.level}</span>
                      </div>
                    )}
                    {item.funding_amount && (
                      <div className="flex items-center gap-1">
                        <Award className="h-4 w-4" />
                        <span>{item.funding_amount}</span>
                      </div>
                    )}
                    {item.compensation_status && (
                      <div className="flex items-center gap-1">
                        <Award className="h-4 w-4" />
                        <span>{item.compensation_status}</span>
                      </div>
                    )}
                  </div>
                  <div className="flex flex-col sm:flex-row gap-2 mt-4">
                    <Link 
                      href={item.type === 'scholarship' ? `/scholarships/${item.slug}` : `/opportunities/${item.slug}`}
                      className="w-full sm:w-auto"
                    >
                      <Button variant="primary" className="w-full">
                        View Details
                      </Button>
                    </Link>
                    {(item.official_url || item.source_url) && (
                      <Link 
                        href={item.official_url || item.source_url || '#'} 
                        target="_blank" 
                        rel="noopener noreferrer"
                        className="w-full sm:w-auto"
                      >
                        <Button variant="outline" className="w-full">
                          Official Link
                          <ExternalLink className="ml-2 h-4 w-4" />
                        </Button>
                      </Link>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Pagination */}
          {hasMore && (
            <div className="flex justify-center">
              <Button
                onClick={() => setCurrentPage(p => p + 1)}
                disabled={loading}
              >
                {loading ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : null}
                Load More
              </Button>
            </div>
          )}
        </>
      )}
      
      <ToastContainer toasts={toasts} onClose={removeToast} />
    </div>
  );
}
