/**
 * The ringing tone and the voices. Browsers only allow sound after a tap, so `unlock` has to run
 * inside one. Sound is never needed: if it can't play, the call just goes on in silence.
 */

let context: AudioContext | undefined;
let stopPlaying = () => {};
let microphones = 0;
let muted = false;

/**
 * iPhones treat sound from a page as background sound, and mute it when the phone is on silent.
 * Like a video, a call should be heard. But they also turn off the microphone while the page is
 * only set to play, so this has to follow the microphone. With our sound off there is nothing to
 * hear, and we leave their music alone. Other browsers don't have this setting.
 */
function tellPhone() {
  const { audioSession } = navigator as { audioSession?: { type: string } };
  const quiet = muted ? "auto" : "playback";
  if (audioSession) audioSession.type = microphones ? "play-and-record" : quiet;
}

export const sound = {
  /** Call this directly from a tap. */
  unlock() {
    tellPhone();
    if (typeof AudioContext === "undefined") return;
    context ??= new AudioContext();
    if (context.state !== "running") void context.resume().catch(() => {});
  },

  ready: () => context?.state === "running",

  /** They turned our sound off, or on again. */
  mute(now: boolean) {
    muted = now;
    tellPhone();
    if (muted) sound.hush();
  },

  /** Call this before the microphone opens, and what it returns after it is closed. */
  forMicrophone(): () => void {
    microphones++;
    tellPhone();
    let closed = false;
    return () => {
      if (closed) return;
      closed = true;
      microphones--;
      tellPhone();
    };
  },

  /** The Indian ringing tone: 0.4s on, 0.2s off, 0.4s on, 2s off. */
  ring() {
    sound.hush();
    if (!context || !sound.ready()) return;
    const tone = new OscillatorNode(context, { frequency: 400 });
    const volume = new GainNode(context, { gain: 0 });
    tone.connect(volume).connect(context.destination);
    const start = context.currentTime;
    for (let round = 0; round < 4; round++) {
      for (const beep of [0, 0.6]) {
        const at = start + round * 3 + beep;
        volume.gain.setTargetAtTime(0.07, at, 0.01);
        volume.gain.setTargetAtTime(0, at + 0.4, 0.01);
      }
    }
    tone.start();
    stopPlaying = () => tone.stop();
  },

  /** Finishes when the voice does, or right away if it can't be played or is hushed. */
  async play(voice: ArrayBuffer): Promise<void> {
    sound.hush();
    if (!context || !sound.ready()) return;
    // A tap on "stop" while we unpack it counts too.
    let hushed = false;
    stopPlaying = () => (hushed = true);
    const buffer = await context.decodeAudioData(voice).catch(() => null);
    if (!buffer || hushed) return;
    const source = new AudioBufferSourceNode(context, { buffer });
    source.connect(context.destination);
    await new Promise<void>((done) => {
      // A phone call or a locked screen can freeze the sound. Never wait for it forever.
      const timer = setTimeout(done, buffer.duration * 1000 + 1000);
      stopPlaying = () => {
        source.stop();
        clearTimeout(timer);
        done();
      };
      source.onended = stopPlaying;
      source.start();
    });
  },

  /** How loud a microphone is at this moment. Nothing if this browser can't tell. */
  meter(stream: MediaStream): (() => number) | undefined {
    if (!context || !sound.ready()) return;
    try {
      const listener = new AnalyserNode(context, { fftSize: 2048 });
      context.createMediaStreamSource(stream).connect(listener);
      const wave = new Float32Array(listener.fftSize);
      return () => {
        listener.getFloatTimeDomainData(wave);
        return Math.sqrt(wave.reduce((sum, value) => sum + value * value, 0) / wave.length);
      };
    } catch {
      return;
    }
  },

  hush() {
    const stop = stopPlaying;
    stopPlaying = () => {};
    stop();
  },
};
