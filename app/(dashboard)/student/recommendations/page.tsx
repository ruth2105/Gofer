'use client';

import * as React from 'react';
import { useState, useEffect } from 'react';
import { api } from '@/lib/api/client';
import type { ScholarshipApiRecord, OpportunityApiRecord } from '@/lib/api/client';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/Tabs';
import { Progress } from '@/components/ui/progress';
import { Sparkles, GraduationCap, Briefcase, ExternalLink, Calendar, MapPin, Award, Loader2, AlertCircle } from 'lucide-react';
import Link from 'next/link';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { EmptyState } from '@/components/ui/EmptyState';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import { useToast, ToastContainer } from '@/components/ui/Toast';

type ScholarshipMatch = {
  scholarship: ScholarshipApiRecord;
  match_score: number;
  reasons: string[];
  ai_explanation: string | null;
};

type OpportunityMatch = {
  opportunity: OpportunityApiRecord;
  match_score: number;
  reasons: string[];
};

export default function RecommendationsPage() {
  const { addToast, toasts, removeToast } = useToast();
  const [activeTab, setActiveTab] = useState<'scholarships' | 'opportunities'>('scholarships');
  const [scholarshipMatches, setScholarshipMatches] = useState<ScholarshipMatch[]>([]);
  const [opportunityMatches, setOpportunityMatches] = useState<OpportunityMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [profileIncomplete, setProfileIncomplete] = useState(false);
  const [completionPercentage, setCompletionPercentage] = useState(0);

  const fetchRecommendations = React.useCallback(async () => {
    setLoading(true);
    try {
      // Check profile completion
      const completion = await api.students.profileCompletion();
      setCompletionPercentage((completion as any).completion_percentage || 0);
      setProfileIncomplete(((completion as any).completion_percentage || 0) < 50);

      // Fetch AI matches
      const [scholarshipsRes, opportunitiesRes] = await Promise.all([
        (api as any).ai.scholarshipMatches(),
        (api as any).ai.opportunityMatches(),
      ]);

      setScholarshipMatches(scholarshipsRes.matches);
      setOpportunityMatches(opportunitiesRes.matches);
    } catch (error) {
      console.error('Error fetching recommendations:', error);
      addToast({
        title: 'Error loading recommendations',
        description: 'Failed to fetch your personalized matches. Please try again.',
        variant: 'error',
      });
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => {
    fetchRecommendations();
  }, [fetchRecommendations]);

  const getMatchScoreColor = (score: number) => {
    if (score >= 80) return 'text-green-600';
    if (score >= 60) return 'text-blue-600';
    if (score >= 40) return 'text-yellow-600';
    return 'text-gray-600';
  };

  const getMatchScoreBadge = (score: number) => {
    if (score >= 80) return <Badge className="bg-green-500">Excellent Match</Badge>;
    if (score >= 60) return <Badge className="bg-blue-500">Good Match</Badge>;
    if (score >= 40) return <Badge className="bg-yellow-500">Fair Match</Badge>;
    return <Badge variant="warning">Low Match</Badge>;
  };

  if (loading) {
    return (
      <DashboardLayout title="AI Recommendations">
        <div className="flex justify-center items-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-brand-gold" />
        </div>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout 
      title="AI Recommendations"
      description="Personalized opportunities matched to your profile using AI"
    >


      {/* Profile Completion Alert */}
      {profileIncomplete && (
        <Alert className="mb-6">
          <AlertCircle className="h-4 w-4" />
          <AlertTitle>Complete Your Profile for Better Matches</AlertTitle>
          <AlertDescription className="space-y-2">
            <p>
              Your profile is {completionPercentage}% complete. Add more information to get more accurate recommendations.
            </p>
            <Progress value={completionPercentage} className="w-full" />
            <Link href="/dashboard/profile">
              <Button size="sm" className="mt-2">Complete Profile</Button>
            </Link>
          </AlertDescription>
        </Alert>
      )}

      {/* Category Tabs */}
      <Tabs value={activeTab} onValueChange={(val) => setActiveTab(val as 'scholarships' | 'opportunities')} className="mb-6">
        <TabsList className="grid w-full grid-cols-2 h-auto">
          <TabsTrigger value="scholarships" className="flex items-center gap-1 sm:gap-2 text-xs sm:text-sm">
            <GraduationCap className="h-3 w-3 sm:h-4 sm:w-4" />
            <span className="hidden sm:inline">Scholarships</span>
            <span className="sm:hidden">Scholar.</span>
            <span>({scholarshipMatches.length})</span>
          </TabsTrigger>
          <TabsTrigger value="opportunities" className="flex items-center gap-1 sm:gap-2 text-xs sm:text-sm">
            <Briefcase className="h-3 w-3 sm:h-4 sm:w-4" />
            <span className="hidden sm:inline">Opportunities</span>
            <span className="sm:hidden">Opport.</span>
            <span>({opportunityMatches.length})</span>
          </TabsTrigger>
        </TabsList>
      </Tabs>

      {/* Scholarship Recommendations */}
      {activeTab === 'scholarships' && (
        <div className="space-y-4">
          {scholarshipMatches.length === 0 ? (
            <EmptyState
              icon={Sparkles}
              title="No scholarship recommendations yet"
              description="Complete your profile to get personalized AI-powered recommendations"
              action={{
                label: 'Complete Profile',
                href: '/student/profile',
              }}
            />
          ) : (
            scholarshipMatches.map((match, index) => (
              <Card key={match.scholarship.id} className="hover:shadow-lg transition-shadow">
                <CardHeader>
                  <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-2">
                        <Badge variant="default">#{index + 1}</Badge>
                        {getMatchScoreBadge(match.match_score)}
                        <span className={`text-sm font-semibold ${getMatchScoreColor(match.match_score)}`}>
                          {match.match_score}% Match
                        </span>
                      </div>
                      <CardTitle className="text-lg sm:text-xl mb-1">
                        <Link
                          href={`/scholarships/${match.scholarship.slug}`}
                          className="hover:underline break-words"
                        >
                          {match.scholarship.name}
                        </Link>
                      </CardTitle>
                      <CardDescription className="break-words">
                        {match.scholarship.provider}
                      </CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {/* Match Score Progress */}
                  <div>
                    <div className="flex justify-between mb-2">
                      <span className="text-sm font-medium">Match Score</span>
                      <span className="text-sm font-medium">{match.match_score}%</span>
                    </div>
                    <Progress value={match.match_score} className="h-2" />
                  </div>

                  {/* Match Reasons */}
                  <div>
                    <h4 className="text-sm font-semibold mb-2">Why this matches you:</h4>
                    <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
                      {match.reasons.map((reason, i) => (
                        <li key={i}>{reason}</li>
                      ))}
                    </ul>
                  </div>

                  {/* AI Explanation */}
                  {match.ai_explanation && (
                    <div className="bg-purple-50 dark:bg-purple-950 p-4 rounded-md">
                      <h4 className="text-sm font-semibold mb-2 flex items-center gap-2">
                        <Sparkles className="h-4 w-4 text-purple-500" />
                        AI Insight
                      </h4>
                      <p className="text-sm text-muted-foreground">
                        {match.ai_explanation}
                      </p>
                    </div>
                  )}

                  {/* Scholarship Details */}
                  <div className="flex flex-wrap gap-3 sm:gap-4 text-sm">
                    {match.scholarship.country && (
                      <div className="flex items-center gap-1">
                        <MapPin className="h-4 w-4" />
                        <span>{match.scholarship.country}</span>
                      </div>
                    )}
                    {match.scholarship.application_deadline && (
                      <div className="flex items-center gap-1">
                        <Calendar className="h-4 w-4" />
                        <span>Deadline: {new Date(match.scholarship.application_deadline).toLocaleDateString()}</span>
                      </div>
                    )}
                    {match.scholarship.amount && (
                      <div className="flex items-center gap-1">
                        <Award className="h-4 w-4" />
                        <span>{match.scholarship.amount}</span>
                      </div>
                    )}
                  </div>

                  {/* Actions */}
                  <div className="flex flex-col sm:flex-row gap-2">
                    <Link href={`/scholarships/${match.scholarship.slug}`} className="w-full sm:w-auto">
                      <Button variant="primary" className="w-full">
                        View Details
                      </Button>
                    </Link>
                    {match.scholarship.website_url && (
                      <Link 
                        href={match.scholarship.website_url} 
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
            ))
          )}
        </div>
      )}

      {/* Opportunity Recommendations */}
      {activeTab === 'opportunities' && (
        <div className="space-y-4">
          {opportunityMatches.length === 0 ? (
            <EmptyState
              icon={Sparkles}
              title="No opportunity recommendations yet"
              description="Complete your profile to get personalized AI-powered recommendations"
              action={{
                label: 'Complete Profile',
                href: '/student/profile',
              }}
            />
          ) : (
            opportunityMatches.map((match, index) => (
              <Card key={match.opportunity.id} className="hover:shadow-lg transition-shadow">
                <CardHeader>
                  <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-2">
                        <Badge variant="default">#{index + 1}</Badge>
                        {getMatchScoreBadge(match.match_score)}
                        <Badge variant="default">{match.opportunity.category}</Badge>
                        <span className={`text-sm font-semibold ${getMatchScoreColor(match.match_score)}`}>
                          {match.match_score}% Match
                        </span>
                      </div>
                      <CardTitle className="text-lg sm:text-xl mb-1">
                        <Link
                          href={`/opportunities/${match.opportunity.slug}`}
                          className="hover:underline break-words"
                        >
                          {match.opportunity.title}
                        </Link>
                      </CardTitle>
                      <CardDescription className="break-words">
                        {match.opportunity.organization}
                      </CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {/* Match Score Progress */}
                  <div>
                    <div className="flex justify-between mb-2">
                      <span className="text-sm font-medium">Match Score</span>
                      <span className="text-sm font-medium">{match.match_score}%</span>
                    </div>
                    <Progress value={match.match_score} className="h-2" />
                  </div>

                  {/* Match Reasons */}
                  <div>
                    <h4 className="text-sm font-semibold mb-2">Why this matches you:</h4>
                    <ul className="list-disc list-inside space-y-1 text-sm text-muted-foreground">
                      {match.reasons.map((reason, i) => (
                        <li key={i}>{reason}</li>
                      ))}
                    </ul>
                  </div>

                  {/* Opportunity Details */}
                  <div className="flex flex-wrap gap-3 sm:gap-4 text-sm">
                    {match.opportunity.location && (
                      <div className="flex items-center gap-1">
                        <MapPin className="h-4 w-4" />
                        <span>{match.opportunity.location}</span>
                      </div>
                    )}
                    {match.opportunity.application_deadline && (
                      <div className="flex items-center gap-1">
                        <Calendar className="h-4 w-4" />
                        <span>Deadline: {new Date(match.opportunity.application_deadline).toLocaleDateString()}</span>
                      </div>
                    )}
                    {match.opportunity.compensation_status && (
                      <div className="flex items-center gap-1">
                        <Award className="h-4 w-4" />
                        <span>{match.opportunity.compensation_status}</span>
                      </div>
                    )}
                  </div>

                  {/* Actions */}
                  <div className="flex flex-col sm:flex-row gap-2">
                    <Link href={`/opportunities/${match.opportunity.slug}`} className="w-full sm:w-auto">
                      <Button variant="primary" className="w-full">
                        View Details
                      </Button>
                    </Link>
                    {match.opportunity.official_website && (
                      <Link 
                        href={match.opportunity.official_website} 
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
            ))
          )}
        </div>
      )}
      
      <ToastContainer toasts={toasts} onClose={removeToast} />
    </DashboardLayout>
  );
}
