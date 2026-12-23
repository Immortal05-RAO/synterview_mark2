import React from 'react';
import { ScanFace } from 'lucide-react';
import type { StoredBodyLanguage } from '../../utils/bodyLanguageStore';

interface BodyLanguageReportProps {
  data: StoredBodyLanguage;
}

const barTone = (v: number) => (v >= 70 ? 'bg-emerald-500' : v >= 50 ? 'bg-amber-400' : 'bg-red-400');

const ADVICE: Record<string, string> = {
  eyeContact: 'Look into the camera lens, not at your own image, while you answer.',
  posture: 'Sit tall with your shoulders level and back against the chair.',
  steadiness: 'Keep your head and shoulders still; use deliberate hand gestures instead of fidgeting.',
  expression: 'Relax your face and smile briefly when you greet and conclude each answer.',
};

export const BodyLanguageReport: React.FC<BodyLanguageReportProps> = ({ data }) => {
  const s = data.session;
  if (!s || s.samples < 5) return null;

  const rows: { key: keyof typeof ADVICE; label: string; value: number }[] = [
    { key: 'eyeContact', label: 'Eye contact', value: s.eyeContact },
    { key: 'posture', label: 'Posture', value: s.posture },
    { key: 'steadiness', label: 'Steadiness', value: s.steadiness },
    { key: 'expression', label: 'Expression', value: s.expression },
  ];
  const weakest = [...rows].sort((a, b) => a.value - b.value)[0];

  return (
    <div className="bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm space-y-5">
      <div className="flex items-center justify-between pb-3 border-b border-slate-100">
        <div className="flex items-center gap-2 text-slate-800 font-bold text-base">
          <div className="w-8 h-8 rounded-xl bg-orange-100 text-[#FF6B00] flex items-center justify-center">
            <ScanFace className="w-4 h-4 stroke-[2.5]" />
          </div>
          <span>Camera-based indicators</span>
        </div>
        <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">
          Camera analysis · {s.facePresentPct}% in frame
        </span>
      </div>

      <div>
        <div className="space-y-2.5">
          {rows.map((row) => (
            <div key={row.key}>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-slate-600 font-medium">{row.label}</span>
                <span className="font-semibold text-slate-800">{row.value}</span>
              </div>
              <div className="w-full bg-slate-100 rounded-sm h-1.5 overflow-hidden">
                <div className={`h-full ${barTone(row.value)}`} style={{ width: `${row.value}%` }} />
              </div>
            </div>
          ))}
        </div>
      </div>
      <p className="text-[11px] text-slate-400">
        These describe what the camera saw. They depend on lighting and camera position and do not measure confidence or
        attention.
      </p>

      {weakest.value < 70 && (
        <p className="text-xs text-slate-700 border-l-2 border-[#FF6B00] pl-3 leading-relaxed">
          <span className="font-semibold">Focus on {weakest.label.toLowerCase()}:</span> {ADVICE[weakest.key]}
        </p>
      )}
    </div>
  );
};
