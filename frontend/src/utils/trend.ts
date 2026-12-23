import type { InterviewConfig } from '../api/interviews';
import type { DimensionScores } from './dimensions';

export type TrendPoint = { session: string } & DimensionScores;

// Oldest-first series built from completed interviews, one value per dimension.
export const buildTrend = (interviews: InterviewConfig[]): TrendPoint[] =>
  interviews
    .filter((i) => i.status === 'COMPLETED' && i.scores)
    .slice()
    .sort((a, b) => new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime())
    .map((i, idx) => ({ session: `S${idx + 1}`, ...(i.scores as DimensionScores) }));

export const averageOf = (values: number[]) =>
  values.length ? Math.round(values.reduce((a, b) => a + b, 0) / values.length) : null;
