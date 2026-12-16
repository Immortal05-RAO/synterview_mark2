import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Mic, Award, MessageSquare, Code2 } from 'lucide-react';
import { StatCard } from '../components/dashboard/StatCard';
import { PerformanceChart } from '../components/dashboard/PerformanceChart';
import { SessionSummary } from '../components/dashboard/SessionSummary';
import { useAuth } from '../context/AuthContext';
import { interviewsApi } from '../api/interviews';
import type { InterviewConfig } from '../api/interviews';
import { buildTrend } from '../utils/trend';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [interviews, setInterviews] = useState<InterviewConfig[]>([]);

  const [latestMetrics, setLatestMetrics] = useState<{ label: string; value: number }[]>();

  // The list is newest first, so the first completed entry is the most recent session
  const latestId = interviews.find((i) => i.status === 'COMPLETED')?.id;
  useEffect(() => {
    if (!latestId) return;
    interviewsApi
      .getReport(latestId)
      .then(({ report }) =>
        setLatestMetrics([
          { label: 'Technical', value: report.technicalScore },
          { label: 'Relevance', value: report.relevanceScore },
          { label: 'Clarity', value: report.clarityScore },
          { label: 'Communication', value: report.communicationScore },
          { label: 'Confidence', value: report.confidenceScore },
        ])
      )
      .catch(() => setLatestMetrics(undefined));
  }, [latestId]);

  useEffect(() => {
    const fetchInterviews = async () => {
      try {
        const res = await interviewsApi.list();
        if (res.success) {
          setInterviews(res.interviews);
        }
      } catch {
        // Leave the list empty if the request fails
      }
    };
    fetchInterviews();
  }, []);

  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';
  const firstName = user?.name ? user.name.split(' ')[0] : 'there';
  const totalCompleted = interviews.filter((i) => i.status === 'COMPLETED').length;

  const inProgress = interviews.filter((i) => i.status === 'IN_PROGRESS').length;
  // Only finished interviews count towards scores
  const validScores = buildTrend(interviews).map((t) => t.overall);

  const avgOverall = validScores.length > 0
    ? Math.round(validScores.reduce((a, b) => a + b, 0) / validScores.length)
    : 0;

  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      {/* Top Greeting Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-extrabold text-slate-800 tracking-tight">
            {greeting}, {firstName} 👋
          </h2>
          <p className="text-xs font-medium text-slate-500 mt-1">
            You have completed {totalCompleted} practice session{totalCompleted === 1 ? '' : 's'} so far.
          </p>
        </div>

        <button
          onClick={() => navigate('/interview/new')}
          className="bg-[#FF6B00] hover:bg-[#E56000] text-white font-bold py-2.5 px-4 rounded-xl shadow-md shadow-orange-500/20 flex items-center justify-center gap-1.5 transition-all text-xs active:scale-[0.99]"
        >
          <Plus className="w-4 h-4 stroke-[3]" />
          <span>New Interview</span>
        </button>
      </div>

      {/* 4 Stat Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          title="COMPLETED"
          value={totalCompleted}
          subtext={totalCompleted ? 'Finished interviews' : 'No sessions yet'}
          icon={Mic}
          iconColorBg="bg-blue-50"
          iconColorText="text-blue-600"
        />
        <StatCard
          title="AVG OVERALL SCORE"
          value={validScores.length ? avgOverall : '—'}
          maxScore={100}
          subtext={validScores.length ? `Across ${validScores.length} scored` : 'No scores yet'}
          icon={Award}
          iconColorBg="bg-orange-50"
          iconColorText="text-[#FF6B00]"
        />
        <StatCard
          title="BEST SCORE"
          value={validScores.length ? Math.max(...validScores) : '—'}
          maxScore={100}
          subtext={validScores.length ? 'Your strongest session' : 'No scores yet'}
          icon={MessageSquare}
          iconColorBg="bg-emerald-50"
          iconColorText="text-emerald-600"
        />
        <StatCard
          title="IN PROGRESS"
          value={inProgress}
          subtext={inProgress ? 'Resume from History' : 'Nothing pending'}
          icon={Code2}
          iconColorBg="bg-purple-50"
          iconColorText="text-purple-600"
        />
      </div>

      {/* Main Grid: Performance Trend + Session Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <PerformanceChart data={buildTrend(interviews)} />
        </div>
        <div className="lg:col-span-1">
          <SessionSummary metrics={latestMetrics} />
        </div>
      </div>
    </div>
  );
};
