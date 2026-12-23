/** The four things an answer is looked at for. They are shown side by side and never added up. */
export const DIMENSIONS = [
  { key: 'technical', label: 'Technical', color: '#A855F7' },
  { key: 'relevance', label: 'Relevance', color: '#3B82F6' },
  { key: 'clarity', label: 'Clarity', color: '#22C55E' },
  { key: 'communication', label: 'Communication', color: '#FF6B00' },
] as const;

export type Dimension = (typeof DIMENSIONS)[number]['key'];
export type DimensionScores = Record<Dimension, number>;
