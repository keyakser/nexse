// Microphone recording with a live level meter. Prefers Opus in WebM; Safari
// gives MP4/AAC. Analysis (peak/RMS) is local and only drives warnings.

export interface Take {
  blob: Blob;
  mime: string;
  durationMs: number;
  peak: number; // 0..1
  rms: number; // 0..1
}

const TYPES = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4', 'audio/webm'];

export function supported(): boolean {
  return typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia;
}

export class Recorder {
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private rec: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private started = 0;
  private peak = 0;
  private sumSq = 0;
  private samples = 0;
  private raf = 0;
  onLevel: (level: number) => void = () => {};

  async open(): Promise<void> {
    if (this.stream) return;
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true, channelCount: 1 },
    });
    this.ctx = new AudioContext();
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 1024;
    src.connect(this.analyser);
  }

  get recording(): boolean {
    return this.rec?.state === 'recording';
  }

  start(): void {
    if (!this.stream || !this.analyser) throw new Error('not open');
    void this.ctx?.resume();
    const mimeType = TYPES.find((t) => MediaRecorder.isTypeSupported(t));
    this.rec = new MediaRecorder(this.stream, mimeType ? { mimeType } : undefined);
    this.chunks = [];
    this.peak = this.sumSq = this.samples = 0;
    this.rec.ondataavailable = (e) => e.data.size && this.chunks.push(e.data);
    this.rec.start();
    this.started = performance.now();
    const buf = new Float32Array(this.analyser.fftSize);
    const tick = () => {
      this.analyser!.getFloatTimeDomainData(buf);
      let p = 0;
      let s = 0;
      for (const v of buf) {
        const a = Math.abs(v);
        if (a > p) p = a;
        s += v * v;
      }
      this.peak = Math.max(this.peak, p);
      this.sumSq += s;
      this.samples += buf.length;
      this.onLevel(Math.min(1, Math.sqrt(s / buf.length) * 4));
      this.raf = requestAnimationFrame(tick);
    };
    tick();
  }

  stop(): Promise<Take> {
    const rec = this.rec;
    if (!rec) return Promise.reject(new Error('not recording'));
    cancelAnimationFrame(this.raf);
    this.onLevel(0);
    return new Promise((resolve) => {
      rec.onstop = () => {
        const mime = rec.mimeType || 'audio/webm';
        resolve({
          blob: new Blob(this.chunks, { type: mime }),
          mime,
          durationMs: Math.round(performance.now() - this.started),
          peak: this.peak,
          rms: this.samples ? Math.sqrt(this.sumSq / this.samples) : 0,
        });
      };
      rec.stop();
    });
  }

  elapsedMs(): number {
    return this.recording ? performance.now() - this.started : 0;
  }

  close(): void {
    cancelAnimationFrame(this.raf);
    this.stream?.getTracks().forEach((t) => t.stop());
    void this.ctx?.close();
    this.stream = this.ctx = this.analyser = this.rec = null;
  }
}

export type Warning = 'too_quiet' | 'clipping' | 'too_short' | null;

export function check(take: Take, minMs = 600): Warning {
  if (take.durationMs < minMs) return 'too_short';
  if (take.peak >= 0.99) return 'clipping';
  if (take.rms < 0.01) return 'too_quiet';
  return null;
}
