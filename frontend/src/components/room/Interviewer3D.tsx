import React, { useEffect, useRef, useState } from 'react';
import { createInterviewer } from '../../avatar/createInterviewer';
import type { Activity, Interviewer, VoicePlayer } from '../../avatar/createInterviewer';
import type { VoiceGender } from '../../hooks/useTextToSpeech';
import { InterviewerAvatar } from './InterviewerAvatar';

interface Interviewer3DProps {
  name: string;
  gender: VoiceGender;
  activity: Activity;
  /** Loudness of the voice, only used by the drawn fallback character */
  mouthLevel: number | null;
  onPlayerReady: (player: VoicePlayer | null) => void;
}

// The interviewer as a 3D character. Falls back to the drawn one if 3D graphics are unavailable.
export const Interviewer3D: React.FC<Interviewer3DProps> = ({ name, gender, activity, mouthLevel, onPlayerReady }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const interviewerRef = useRef<Interviewer | null>(null);
  const activityRef = useRef<Activity>(activity);
  const [loaded, setLoaded] = useState<{ gender: VoiceGender; ok: boolean } | null>(null);
  const status = loaded?.gender !== gender ? 'loading' : loaded.ok ? 'ready' : 'failed';

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    // A fresh element per character, so one that is still loading can be dropped cleanly
    const host = document.createElement('div');
    host.className = 'absolute inset-0';
    container.appendChild(host);
    let cancelled = false;

    createInterviewer(host, gender)
      .then((interviewer) => {
        if (cancelled) {
          interviewer.dispose();
          return;
        }
        interviewerRef.current = interviewer;
        interviewer.setActivity(activityRef.current);
        onPlayerReady(interviewer.player);
        setLoaded({ gender, ok: true });
      })
      .catch((error) => {
        console.warn('3D interviewer unavailable:', error);
        if (!cancelled) setLoaded({ gender, ok: false });
      });

    return () => {
      cancelled = true;
      host.remove();
      if (interviewerRef.current) {
        onPlayerReady(null);
        interviewerRef.current.dispose();
        interviewerRef.current = null;
      }
    };
  }, [gender, onPlayerReady]);

  useEffect(() => {
    activityRef.current = activity;
    interviewerRef.current?.setActivity(activity);
  }, [activity]);

  return (
    <div className="absolute inset-0 bg-gradient-to-b from-slate-500 via-slate-700 to-slate-900 overflow-hidden">
      {/* A soft, out-of-focus office behind the character: a window and a shelf */}
      <div aria-hidden="true" className="absolute inset-0 blur-md opacity-60">
        <div className="absolute left-[6%] top-[10%] w-[22%] h-[52%] rounded-sm bg-sky-100/40" />
        <div className="absolute left-[17%] top-[10%] w-[1.5%] h-[52%] bg-slate-600/70" />
        <div className="absolute right-[5%] top-[30%] w-[24%] h-[2%] bg-amber-900/70" />
        <div className="absolute right-[22%] top-[17%] w-[4%] h-[13%] rounded-sm bg-orange-300/60" />
        <div className="absolute right-[17%] top-[20%] w-[4%] h-[10%] rounded-sm bg-slate-200/50" />
        <div className="absolute right-[8%] top-[19%] w-[7%] h-[11%] rounded-full bg-emerald-600/60" />
      </div>
      <div
        ref={containerRef}
        role="img"
        aria-label={`Interviewer ${name}, ${activity}`}
        className="absolute inset-0"
        data-avatar={status}
      />
      {status === 'loading' && (
        <div className="absolute inset-0 flex items-center justify-center text-sm font-medium text-slate-200">
          {name} is joining the call...
        </div>
      )}
      {status === 'failed' && (
        <div className="absolute inset-0">
          <InterviewerAvatar
            gender={gender}
            isSpeaking={activity === 'speaking'}
            isListening={activity === 'listening'}
            mouthLevel={mouthLevel}
          />
        </div>
      )}
    </div>
  );
};
