import React, { useEffect, useState } from 'react';
import { PerformanceChart } from '../components/dashboard/PerformanceChart';
import { interviewsApi } from '../api/interviews';
import type { InterviewConfig } from '../api/interviews';
import { averageOf, buildTrend } from '../utils/trend';
import { DIMENSIONS } from '../utils/dimensions';

export const ProgressPage: React.FC = () => {
  const [interviews, setInterviews] = useState<InterviewConfig[]>([]);

  useEffect(() => {
    interviewsApi
      .list()
      .then((res) => {
        if (res.success) setInterviews(res.interviews);
      })
      .catch(() => setInterviews([]));
  }, []);

  const trend = buildTrend(interviews);
  return (
    <div className="space-y-6 animate-in fade-in duration-300">
      <div>
        <h2 className="text-2xl font-extrabold text-slate-800 tracking-tight">Analytics & Progress</h2>
        <p className="text-xs font-medium text-slate-500 mt-1">
          Track each aspect of your answers across completed interview sessions.
        </p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {DIMENSIONS.map((d) => {
          const values = trend.map((t) => t[d.key]);
          const change = values.length > 1 ? values[values.length - 1] - values[0] : null;
          return (
            <div key={d.key} className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-1">
              <span className="text-xs font-semibold text-slate-400">Average {d.label.toLowerCase()}</span>
              <div className="text-2xl font-extrabold text-slate-800">{averageOf(values) ?? '—'}</div>
              {change !== null && (
                <p className="text-xs text-slate-500 font-medium">
                  {change > 0 ? '+' : ''}
                  {change} since first session
                </p>
              )}
            </div>
          );
        })}
      </div>

      <PerformanceChart data={trend} />
    </div>
  );
};
