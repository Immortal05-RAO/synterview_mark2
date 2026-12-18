// The avatar libraries ship without TypeScript types; only what this app uses is declared here.

declare module '@met4citizen/talkinghead' {
  export class TalkingHead {
    constructor(node: HTMLElement, options?: Record<string, unknown>);
    opt: { update: ((dt: number) => void) | null };
    audioCtx: AudioContext;
    audioReverbNode: AudioNode;
    audioSpeechGainNode: GainNode;
    mtAvatar: Record<string, object>;
    animQueue: unknown[];
    animMoods: { neutral: { anims: { name: string; alt?: unknown[] }[] } };
    animFactory(template: { name: string; dt: number[]; vs: Record<string, (number | null)[]> }): unknown;
    showAvatar(avatar: Record<string, unknown>): Promise<void>;
    setView(view: 'full' | 'mid' | 'upper' | 'head', options?: Record<string, number>): void;
    speakAudio(speech: { audio: AudioBuffer }): void;
    speakMarker(onMarker: () => void): void;
    stopSpeaking(): void;
    lookAtCamera(milliseconds: number): void;
    makeEyeContact(milliseconds: number): void;
    dispose(): void;
  }
}

declare module '@met4citizen/headaudio/dist/headaudio.min.mjs' {
  export class HeadAudio extends AudioWorkletNode {
    constructor(context: AudioContext, options?: Record<string, unknown>);
    loadModel(url: string): Promise<void>;
    onvalue: ((morphTarget: string, value: number) => void) | null;
    update(deltaMilliseconds: number): void;
  }
}
