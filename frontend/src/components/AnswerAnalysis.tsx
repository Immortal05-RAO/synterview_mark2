import React from 'react';
import type { Evaluation } from '../api/interviews';

const Level: React.FC<{ title: string; children: React.ReactNode }> = ({ title, children }) => (
  <div>
    <span className="font-semibold text-slate-700">{title}</span>
    <div className="text-slate-600 leading-relaxed">{children}</div>
  </div>
);

/** The lexical, semantic and generative levels, each on its own. */
export const AnswerAnalysis: React.FC<{ evaluation: Evaluation }> = ({ evaluation }) => {
  const { lexical, semanticSimilarity, relevance, missingConcepts = [], clarityObservations = [], source } = evaluation;
  return (
    <div className="space-y-2.5 text-xs mt-2">
      {lexical && (
        <Level title="Words">
          {lexical.words} words, {lexical.sentences} sentences.
          {lexical.coveredTerms.length > 0 && ` Question terms used: ${lexical.coveredTerms.join(', ')}.`}
        </Level>
      )}
      <Level title="Meaning">
        {semanticSimilarity == null
          ? 'Similarity to the question is not available.'
          : `Similarity to the question: ${semanticSimilarity.toFixed(2)} (1 is closest).`}
      </Level>
      {relevance && <Level title="Relevance">{relevance}</Level>}
      {missingConcepts.length > 0 && <Level title="Not mentioned">{missingConcepts.join(', ')}</Level>}
      {clarityObservations.length > 0 && <Level title="Clarity">{clarityObservations.join(' ')}</Level>}
      {source && (
        <p className="text-[11px] text-slate-400">
          {source === 'ai'
            ? 'Observations and scores written by an AI model.'
            : 'No AI model is configured: observations and scores come from simple rules.'}
        </p>
      )}
    </div>
  );
};
