import React from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts';
import { DIMENSIONS } from '../../utils/dimensions';
import type { TrendPoint } from '../../utils/trend';

interface PerformanceChartProps {
  data?: TrendPoint[];
}

export const PerformanceChart: React.FC<PerformanceChartProps> = ({ data = [] }) => {
  const hasData = data && data.length > 0;

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col justify-between h-[360px]">
      {/* Chart Header */}
      <div className="flex items-start justify-between mb-4">
        <div>
          <h3 className="text-base font-bold text-slate-800">Performance Trend</h3>
          <p className="text-xs text-slate-400">Each aspect across sessions</p>
        </div>

        {/* Legend */}
        <div className="flex flex-wrap items-center gap-3 text-xs font-semibold">
          {DIMENSIONS.map((d) => (
            <div key={d.key} className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: d.color }} />
              <span className="text-slate-600">{d.label}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Chart Canvas */}
      <div className="flex-1 w-full relative">
        {!hasData ? (
          <div className="w-full h-full border border-dashed border-slate-200 rounded-xl flex flex-col items-center justify-center p-6 text-center bg-slate-50/50">
            <p className="text-sm font-bold text-slate-700">No interview data yet</p>
            <p className="text-xs text-slate-400 mt-1">
              Complete your first interview to see your performance trend.
            </p>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
              <XAxis dataKey="session" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
              <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
              <Tooltip
                contentStyle={{ backgroundColor: '#ffffff', borderRadius: '12px', borderColor: '#e2e8f0', boxShadow: '0 4px 12px rgba(0,0,0,0.05)' }}
                labelStyle={{ fontWeight: 'bold', color: '#1e293b' }}
              />
              {DIMENSIONS.map((d) => (
                <Line key={d.key} type="monotone" dataKey={d.key} name={d.label} stroke={d.color} strokeWidth={2.5} dot={{ r: 3, fill: d.color }} />
              ))}
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
};
