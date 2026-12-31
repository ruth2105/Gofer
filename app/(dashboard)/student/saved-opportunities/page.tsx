'use client';

import * as React from 'react';
import { useState, useEffect } from 'react';
import { api } from '@/lib/api/client';
import type { SavedOpportunityApiRecord, OpportunityApiRecord } from '@/lib/api/client';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Textarea } from '@/components/ui/textarea';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/Select';
import { Bookmark, Trash2, ExternalLink, Calendar, MapPin, Loader2, FileText } from 'lucide-react';
import Link from 'next/link';
import { EmptyState } from '@/components/ui/EmptyState';
import { DashboardLayout } from '@/components/layout/DashboardLayout';
import { useToast, ToastContainer } from '@/components/ui/Toast';
import { ConfirmDialog } from '@/components/ui/Dialog';

export default function SavedOpportunitiesPage() {
  const { addToast, toasts, removeToast } = useToast();
  const [savedOpportunities, setSavedOpportunities] = useState<SavedOpportunityApiRecord[]>([]);
  const [opportunityDetails, setOpportunityDetails] = useState<Map<string, OpportunityApiRecord>>(new Map());
  const [loading, setLoading] = useState(true);
  const [editingNotes, setEditingNotes] = useState<string | null>(null);
  const [notesText, setNotesText] = useState('');
  const [deleteConfirmId, setDeleteConfirmId] = useState<string | null>(null);

  const fetchSavedOpportunities = React.useCallback(async () => {
    setLoading(true);
    try {
      // Fetch saved opportunities
      const response = await api.applications.savedOpportunities.list();
      setSavedOpportunities(response.results);

      // Fetch details for each opportunity
      const detailsMap = new Map<string, OpportunityApiRecord>();
      await Promise.all(
        response.results.map(async (saved) => {
          try {
            // The saved.opportunity field contains the ID, we need to get the slug
            // For now, we'll fetch by assuming the API accepts ID
            const opportunity = await api.opportunities.get(saved.opportunity);
            detailsMap.set(saved.opportunity, opportunity);
          } catch (error) {
            console.error(`Error fetching opportunity ${saved.opportunity}:`, error);
          }
        })
      );
      setOpportunityDetails(detailsMap);
    } catch (error) {
      console.error('Error fetching saved opportunities:', error);
      addToast({
        title: 'Error loading saved opportunities',
        description: 'Failed to fetch your saved opportunities. Please try again.',
        variant: 'error',
      });
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => {
    fetchSavedOpportunities();
  }, [fetchSavedOpportunities]);

  const handleRemove = async (id: string) => {
    try {
      await api.applications.savedOpportunities.remove(id);
      setSavedOpportunities(prev => prev.filter(s => s.id !== id));
      addToast({
        title: 'Opportunity removed',
        description: 'Successfully removed from your saved opportunities.',
        variant: 'success',
      });
    } catch (error) {
      console.error('Error removing saved opportunity:', error);
      addToast({
        title: 'Error removing opportunity',
        description: 'Failed to remove opportunity. Please try again.',
        variant: 'error',
      });
    }
  };

  const handleUpdateStatus = async (id: string, status: SavedOpportunityApiRecord['status']) => {
    try {
      const updated = await api.applications.savedOpportunities.update(id, { status });
      setSavedOpportunities(prev =>
        prev.map(s => (s.id === id ? updated : s))
      );
      addToast({
        title: 'Status updated',
        description: 'Application status updated successfully.',
        variant: 'success',
      });
    } catch (error) {
      console.error('Error updating status:', error);
      addToast({
        title: 'Error updating status',
        description: 'Failed to update status. Please try again.',
        variant: 'error',
      });
    }
  };

  const handleSaveNotes = async (id: string) => {
    try {
      const updated = await api.applications.savedOpportunities.update(id, { notes: notesText });
      setSavedOpportunities(prev =>
        prev.map(s => (s.id === id ? updated : s))
      );
      setEditingNotes(null);
      setNotesText('');
      addToast({
        title: 'Notes saved',
        description: 'Your notes have been saved successfully.',
        variant: 'success',
      });
    } catch (error) {
      console.error('Error saving notes:', error);
      addToast({
        title: 'Error saving notes',
        description: 'Failed to save notes. Please try again.',
        variant: 'error',
      });
    }
  };

  const getStatusBadge = (status: SavedOpportunityApiRecord['status']) => {
    const variants: Record<string, { color: string; label: string }> = {
      INTERESTED: { color: 'bg-blue-500', label: 'Interested' },
      APPLIED: { color: 'bg-green-500', label: 'Applied' },
      INTERVIEWING: { color: 'bg-yellow-500', label: 'Interviewing' },
      ACCEPTED: { color: 'bg-green-600', label: 'Accepted' },
      REJECTED: { color: 'bg-red-500', label: 'Rejected' },
      WITHDRAWN: { color: 'bg-gray-500', label: 'Withdrawn' },
    };
    const config = variants[status] || variants.INTERESTED;
    return <Badge className={config.color}>{config.label}</Badge>;
  };

  if (loading) {
    return (
      <DashboardLayout title="Saved Opportunities">
        <div className="flex justify-center items-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-brand-gold" />
        </div>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout 
      title="Saved Opportunities"
      description="Manage and track your saved opportunities"
    >
{savedOpportunities.length === 0 ? (
        <EmptyState
          icon={Bookmark}
          title="No saved opportunities yet"
          description="Start discovering and saving opportunities that interest you"
          action={{
            label: 'Browse Opportunities',
            href: '/global-opportunities',
          }}
        />
      ) : (
        <div className="grid gap-4">
          {savedOpportunities.map((saved) => {
            const opportunity = opportunityDetails.get(saved.opportunity);
            
            return (
              <Card key={saved.id} className="hover:shadow-lg transition-shadow">
                <CardHeader>
                  <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-2">
                        {getStatusBadge(saved.status)}
                        <Badge variant="default">
                          {opportunity?.category || 'Opportunity'}
                        </Badge>
                      </div>
                      <CardTitle className="text-lg sm:text-xl mb-1">
                        {opportunity ? (
                          <Link
                            href={`/opportunities/${opportunity.slug}`}
                            className="hover:underline break-words"
                          >
                            {opportunity.title}
                          </Link>
                        ) : (
                          <span>Loading...</span>
                        )}
                      </CardTitle>
                      {opportunity && (
                        <CardDescription className="break-words">
                          {opportunity.organization}
                        </CardDescription>
                      )}
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setDeleteConfirmId(saved.id)}
                      className="flex-shrink-0"
                    >
                      <Trash2 className="h-5 w-5 text-destructive" />
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {opportunity && (
                    <>
                      <p className="text-sm text-muted-foreground line-clamp-2">
                        {opportunity.description}
                      </p>
                      <div className="flex flex-wrap gap-3 sm:gap-4 text-sm">
                        {opportunity.location && (
                          <div className="flex items-center gap-1">
                            <MapPin className="h-4 w-4" />
                            <span>{opportunity.location}</span>
                          </div>
                        )}
                        {opportunity.application_deadline && (
                          <div className="flex items-center gap-1">
                            <Calendar className="h-4 w-4" />
                            <span>Deadline: {new Date(opportunity.application_deadline).toLocaleString()}</span>
                          </div>
                        )}
                      </div>
                    </>
                  )}

                  {/* Status Update */}
                  <div className="flex flex-col sm:flex-row sm:items-center gap-2">
                    <span className="text-sm font-medium">Status:</span>
                    <Select
                      value={saved.status}
                      onValueChange={(value) => handleUpdateStatus(saved.id, value as SavedOpportunityApiRecord['status'])}
                    >
                      <SelectTrigger className="w-full sm:w-[200px]">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="INTERESTED">Interested</SelectItem>
                        <SelectItem value="APPLIED">Applied</SelectItem>
                        <SelectItem value="INTERVIEWING">Interviewing</SelectItem>
                        <SelectItem value="ACCEPTED">Accepted</SelectItem>
                        <SelectItem value="REJECTED">Rejected</SelectItem>
                        <SelectItem value="WITHDRAWN">Withdrawn</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  {/* Notes */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium flex items-center gap-1">
                        <FileText className="h-4 w-4" />
                        Notes
                      </span>
                      {editingNotes !== saved.id && (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => {
                            setEditingNotes(saved.id);
                            setNotesText(saved.notes || '');
                          }}
                        >
                          {saved.notes ? 'Edit' : 'Add Notes'}
                        </Button>
                      )}
                    </div>
                    {editingNotes === saved.id ? (
                      <div className="space-y-2">
                        <Textarea
                          value={notesText}
                          onChange={(e) => setNotesText(e.target.value)}
                          placeholder="Add your notes here..."
                          rows={3}
                        />
                        <div className="flex gap-2">
                          <Button size="sm" onClick={() => handleSaveNotes(saved.id)}>
                            Save
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => {
                              setEditingNotes(null);
                              setNotesText('');
                            }}
                          >
                            Cancel
                          </Button>
                        </div>
                      </div>
                    ) : (
                      saved.notes && (
                        <p className="text-sm text-muted-foreground bg-muted p-3 rounded-md">
                          {saved.notes}
                        </p>
                      )
                    )}
                  </div>

                  {/* Actions */}
                  <div className="flex flex-col sm:flex-row gap-2">
                    {opportunity && (
                      <>
                        <Link href={`/opportunities/${opportunity.slug}`} className="w-full sm:w-auto">
                          <Button variant="primary" className="w-full">
                            View Details
                          </Button>
                        </Link>
                        {opportunity.official_website && (
                          <Link 
                            href={opportunity.official_website} 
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
                      </>
                    )}
                  </div>

                  {/* Saved Date */}
                  <p className="text-xs text-muted-foreground">
                    Saved on {new Date(saved.created_at).toLocaleDateString()}
                  </p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* Delete Confirmation Dialog */}
      {deleteConfirmId && (
        <ConfirmDialog
          open={true}
          onClose={() => setDeleteConfirmId(null)}
          onConfirm={() => {
            handleRemove(deleteConfirmId);
            setDeleteConfirmId(null);
          }}
          title="Remove saved opportunity"
          description="Are you sure you want to remove this opportunity from your saved list? This action cannot be undone."
          confirmLabel="Remove"
          cancelLabel="Cancel"
        />
      )}
      
      <ToastContainer toasts={toasts} onClose={removeToast} />
    </DashboardLayout>
  );
}
