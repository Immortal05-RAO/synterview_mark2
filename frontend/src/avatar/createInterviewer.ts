import workletUrl from '@met4citizen/headaudio/dist/headworklet.min.mjs?url';
import visemeModelUrl from '@met4citizen/headaudio/dist/model-en-mixed.bin?url';
import type { VoiceGender } from '../hooks/useTextToSpeech';

/** Plays the interviewer's voice through the 3D character, so the lips follow the sound. */
export interface VoicePlayer {
  /** Resolves true when the sentence finished, false when it was stopped; rejects if it cannot be played. */
  play: (data: ArrayBuffer) => Promise<boolean>;
  stop: () => void;
}

export type Activity = 'speaking' | 'listening' | 'thinking' | 'idle';

export interface Interviewer {
  player: VoicePlayer;
  setActivity: (activity: Activity) => void;
  dispose: () => void;
}

// Characters from the TalkingHead project. Their licences are in public/avatars/CREDITS.md.
const CHARACTERS = {
  female: { url: '/avatars/brunette.glb', body: 'F', baseline: {}, maxLookDown: 1 },
  // His model holds its head low and closes its eyelids too far, which reads as not paying attention
  male: {
    url: '/avatars/avatarsdk.glb',
    body: 'M',
    baseline: { headRotateX: -0.1, eyeBlinkLeft: 0, eyeBlinkRight: 0 },
    maxLookDown: 0.1,
  },
} as const;

// Mouth shapes cycled when the voice cannot be analysed (the browser's built-in voice)
const TALKING_SHAPES = ['viseme_aa', 'viseme_E', 'viseme_PP', 'viseme_O', 'viseme_I', 'viseme_DD', 'viseme_U'];

const sleep = (milliseconds: number) => new Promise((resolve) => window.setTimeout(resolve, milliseconds));

export async function createInterviewer(host: HTMLElement, gender: VoiceGender): Promise<Interviewer> {
  // Loaded on demand, so the 3D engine is only downloaded inside the interview room
  const [{ TalkingHead }, { HeadAudio }] = await Promise.all([
    import('@met4citizen/talkinghead'),
    import('@met4citizen/headaudio/dist/headaudio.min.mjs'),
  ]);

  // The library resumes the context without handling failure; closing it later must not raise an error
  const context = new AudioContext();
  const resume = context.resume.bind(context);
  context.resume = () => resume().catch(() => {});
  const suspend = context.suspend.bind(context);
  context.suspend = () => suspend().catch(() => {});

  const head = new TalkingHead(host, {
    audioCtx: context,
    lipsyncModules: [], // lips are driven from the audio itself, not from text
    cameraView: 'upper',
    cameraRotateEnable: false,
    modelFPS: 30,
    // An interviewer on a call mostly looks at you
    avatarIdleEyeContact: 0.7,
    avatarSpeakingEyeContact: 0.8,
    avatarIdleHeadMove: 0.4,
    avatarSpeakingHeadMove: 0.6,
  });

  // An interviewer does not stand with a hand on one hip: keep to the two calm stances
  const stances = head.animMoods.neutral.anims.find((anim) => anim.name === 'pose');
  if (stances) {
    stances.alt = [
      { p: 0.5, delay: [5000, 30000], vs: { pose: ['side'] } },
      { delay: [5000, 30000], vs: { pose: ['straight'] } },
    ];
  }

  // Turning to the camera is worked out from the current stance, and overshoots (staring at the ceiling)
  // while the character is still settling into its first one
  const lookAtCamera = head.lookAtCamera.bind(head);
  let settled = false;
  head.lookAtCamera = (milliseconds) => {
    if (settled) lookAtCamera(milliseconds);
  };

  let lips: InstanceType<typeof HeadAudio>;
  try {
    const character = CHARACTERS[gender];
    await head.showAvatar({
      url: character.url,
      body: character.body,
      baseline: character.baseline,
      avatarMood: 'neutral',
      lipsyncLang: 'en',
    });
    Object.assign(head.mtAvatar.eyesLookDown, { max: character.maxLookDown });

    await context.audioWorklet.addModule(workletUrl);
    lips = new HeadAudio(context, { parameterData: { vadGateActiveDb: -40, vadGateInactiveDb: -60 } });
    await lips.loadModel(visemeModelUrl);
  } catch (error) {
    head.dispose();
    void context.close().catch(() => {});
    throw error;
  }

  // Skip the library's reverb stage, and delay the sound slightly so the lips (which analyse it) are not late
  head.audioReverbNode.disconnect();
  head.audioSpeechGainNode.disconnect();
  head.audioSpeechGainNode.connect(new DelayNode(context, { delayTime: 0.1 })).connect(context.destination);
  head.audioSpeechGainNode.connect(lips);

  let activity: Activity = 'idle';
  let playing = false; // the character's audio has started and not yet ended
  let busy = false; // a sentence is being prepared or heard through the character
  let generation = 0; // bumped on stop, so audio still being prepared never starts late
  let stoppedAt = 0;
  let safetyTimer: number | undefined;
  let behaviourTimer: number | undefined;
  let finish: { resolve: (completed: boolean) => void; reject: (reason: Error) => void } | null = null;

  const setShape = (morphTarget: string, value: number) => {
    const target = head.mtAvatar[morphTarget];
    if (target) Object.assign(target, { newvalue: value, needsUpdate: true });
  };
  lips.onvalue = setShape;

  let shape = 0;
  let shapeHeld = 0;
  let unheard = 0; // how long we have been "speaking" with no sound coming through the character
  head.opt.update = (delta) => {
    lips.update(delta);
    if (activity !== 'speaking' || busy) {
      unheard = 0;
      return;
    }
    unheard += delta;
    if (unheard < 250) return;
    shapeHeld += delta;
    if (shapeHeld > 120) {
      shapeHeld = 0;
      shape = Math.floor(Math.random() * TALKING_SHAPES.length);
    }
    setShape(TALKING_SHAPES[shape], 0.5);
  };

  const animate = (name: string, dt: number[], vs: Record<string, (number | null)[]>) =>
    head.animQueue.push(head.animFactory({ name, dt, vs }));

  // While you answer: keep looking at you, nod now and then, sometimes smile
  const listen = () => {
    head.makeEyeContact(5000);
    const roll = Math.random();
    if (roll < 0.55) {
      animate('nod', [220, 200, 200, 260], { headRotateX: [0.15, 0.02, 0.11, 0] });
    } else if (roll < 0.75) {
      animate('smile', [600, 1400, 900], { mouthSmileLeft: [0.45, 0.45, 0], mouthSmileRight: [0.45, 0.45, 0] });
    }
    behaviourTimer = window.setTimeout(listen, 2200 + Math.random() * 2600);
  };

  const setActivity = (next: Activity) => {
    activity = next;
    window.clearTimeout(behaviourTimer);
    if (next === 'listening') {
      head.lookAtCamera(800);
      behaviourTimer = window.setTimeout(listen, 1400);
    } else if (next === 'thinking') {
      // A short glance down, as if noting your answer (skipped when the reply comes back at once)
      behaviourTimer = window.setTimeout(
        () => animate('note', [350, 900, 450], { headRotateX: [0.16, 0.16, 0], eyesRotateX: [0.45, 0.45, 0] }),
        300
      );
    } else {
      head.lookAtCamera(800);
      head.makeEyeContact(5000);
    }
  };

  const settle = (completed: boolean) => {
    window.clearTimeout(safetyTimer);
    playing = false;
    busy = false;
    const pending = finish;
    finish = null;
    pending?.resolve(completed);
  };

  const player: VoicePlayer = {
    async play(data) {
      const mine = ++generation;
      busy = true;
      try {
        if (context.state !== 'running') await Promise.race([context.resume(), sleep(1000)]);
        if (context.state !== 'running') throw new Error('Audio is blocked until the page is clicked');
        const audio = await context.decodeAudioData(data);
        // The library may still have a short pause queued from a sentence that was just stopped
        const wait = 350 - (performance.now() - stoppedAt);
        if (wait > 0) await sleep(wait);
        if (mine !== generation) return false;

        return await new Promise<boolean>((resolve, reject) => {
          finish = { resolve, reject };
          playing = true;
          head.speakAudio({ audio });
          head.speakMarker(() => {
            if (mine === generation) settle(true);
          });
          // Never leave the conversation waiting if the library does not report the end
          safetyTimer = window.setTimeout(() => settle(true), audio.duration * 1000 + 4000);
        });
      } finally {
        if (mine === generation) busy = false;
      }
    },
    stop() {
      generation += 1;
      busy = false;
      if (!playing) return;
      stoppedAt = performance.now();
      head.stopSpeaking();
      settle(false);
    },
  };

  const dispose = () => {
    generation += 1;
    window.clearTimeout(behaviourTimer);
    window.clearTimeout(safetyTimer);
    const pending = finish;
    finish = null;
    head.dispose();
    void context.close().catch(() => {});
    // Lets the caller finish the sentence without the character
    pending?.reject(new Error('The interviewer was closed'));
  };

  // Frame head and shoulders with a little headroom, like the other person on a video call
  head.setView('upper', { cameraDistance: -1.35, cameraY: -0.24 });
  window.setTimeout(() => (settled = true), 4000);

  return { player, setActivity, dispose };
}
