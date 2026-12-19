/**
 * Recognises the type of a car noise on the phone. Nothing is recorded or sent.
 *
 * There is no library of car noises behind this. It uses what is known about sound:
 * a squeal or whistle is one high steady tone, a worn bearing hums low and steady, a
 * knock is a row of short hits, a leak hisses and worn metal grinds. A voice changes
 * its pitch all the time, so it does not count as a tone.
 */

export type Noise = "tone" | "hum" | "knock" | "hiss" | "grind";
export type Heard = { noise: Noise; hertz: number | null } | null;

const FRAME = 4096;
const HOP = 2048;
const MIN_SECONDS = 1.5;
/** Quieter than this is an empty room. */
const MIN_RMS = 0.002;

/** Magnitudes of one windowed frame. In-place radix-2 FFT. */
export function spectrum(frame: Float32Array): Float32Array {
  const n = frame.length;
  const re = new Float64Array(n);
  const im = new Float64Array(n);
  for (let i = 0, j = 0; i < n; i++) {
    re[j] = frame[i] * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (n - 1)));
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
  }
  for (let size = 2; size <= n; size <<= 1) {
    const half = size >> 1;
    for (let k = 0; k < half; k++) {
      const wr = Math.cos((-2 * Math.PI * k) / size);
      const wi = Math.sin((-2 * Math.PI * k) / size);
      for (let a = k; a < n; a += size) {
        const b = a + half;
        const xr = re[b] * wr - im[b] * wi;
        const xi = re[b] * wi + im[b] * wr;
        re[b] = re[a] - xr;
        im[b] = im[a] - xi;
        re[a] += xr;
        im[a] += xi;
      }
    }
  }
  return Float32Array.from({ length: n / 2 }, (_, i) => Math.hypot(re[i], im[i]));
}

const mean = (xs: ArrayLike<number>) => {
  let sum = 0;
  for (let i = 0; i < xs.length; i++) sum += xs[i];
  return sum / (xs.length || 1);
};

const median = (xs: number[]) => [...xs].sort((a, b) => a - b)[xs.length >> 1] ?? 0;

function strongest(mags: Float32Array, hz: number, from: number, to: number) {
  let best = Math.ceil(from / hz);
  for (let i = best; i < Math.min(mags.length, to / hz); i++) if (mags[i] > mags[best]) best = i;
  return best;
}

/** One steady tone between two limits: far above its surroundings, and always in one place. */
function steadyTone(frames: Float32Array[], hz: number, from: number, to: number) {
  const places: number[] = [];
  for (const mags of frames) {
    const peak = strongest(mags, hz, from, to);
    const around = mags.subarray(Math.max(1, peak - 60), peak + 60);
    const typical = median(Array.from(around));
    if (mags[peak] > 12 * typical) places.push(peak * hz);
  }
  if (places.length < 0.6 * frames.length) return null;
  const middle = median(places);
  const steady = places.filter((f) => Math.abs(f - middle) < Math.max(hz * 1.5, middle * 0.04));
  return steady.length >= 0.6 * frames.length ? middle : null;
}

/** Loudness over time, one value for each 10 ms. */
function envelope(samples: Float32Array, rate: number): number[] {
  const step = Math.round(rate / 100);
  const out: number[] = [];
  for (let i = 0; i + step <= samples.length; i += step) {
    let power = 0;
    for (let j = i; j < i + step; j++) power += samples[j] ** 2;
    out.push(Math.sqrt(power / step));
  }
  return out;
}

/** Short hits with quiet between them. Words are longer than 120 ms and not as sharp. */
function hits(loud: number[]): number {
  const quiet = median(loud);
  const limit = Math.max(quiet * 4, Math.max(...loud) * 0.35);
  let count = 0;
  let long = 0;
  for (let i = 0; i < loud.length; i++) {
    if (loud[i] < limit) continue;
    const start = i;
    while (i < loud.length && loud[i] >= limit) i++;
    const sharp = loud[start] > 2.5 * (loud[start - 2] ?? quiet);
    if (i - start <= 12 && sharp) count++;
    else long++;
  }
  return long > count / 2 ? 0 : count;
}

/** Share of the energy between two limits. */
function share(mags: Float32Array, hz: number, from: number, to: number) {
  let part = 0;
  let all = 0;
  for (let i = Math.ceil(60 / hz); i < mags.length; i++) {
    const power = mags[i] ** 2;
    all += power;
    if (i * hz >= from && i * hz < to) part += power;
  }
  return all ? part / all : 0;
}

/** Near 1 for pure noise, near 0 for tones and voices. */
function flatness(mags: Float32Array, hz: number, from: number, to: number) {
  const band = Array.from(mags.subarray(Math.ceil(from / hz), Math.floor(to / hz)), (m) => m ** 2);
  const average = mean(band);
  return average ? Math.exp(mean(band.map((p) => Math.log(p + 1e-12)))) / average : 0;
}

export function listen(samples: Float32Array, rate: number): Heard {
  if (samples.length < MIN_SECONDS * rate) return null;
  const loud = envelope(samples, rate);
  if (Math.sqrt(mean(loud.map((l) => l * l))) < MIN_RMS) return null;

  const perSecond = (100 * hits(loud)) / loud.length;
  if (perSecond >= 0.8 && perSecond <= 15) return { noise: "knock", hertz: null };

  const hz = rate / FRAME;
  const frames: Float32Array[] = [];
  for (let i = 0; i + FRAME <= samples.length; i += HOP) {
    frames.push(spectrum(samples.subarray(i, i + FRAME)));
  }
  const high = steadyTone(frames, hz, 1200, 12_000);
  if (high) return { noise: "tone", hertz: Math.round(high / 50) * 50 };

  // The rest has to be even in time. A voice comes in syllables.
  const level = mean(loud);
  if (mean(loud.map((l) => Math.abs(l - level))) / level > 0.35) return null;
  const low = steadyTone(frames, hz, 70, 600);
  if (low) return { noise: "hum", hertz: Math.round(low / 5) * 5 };
  const average = Float32Array.from(frames[0], (_, i) => mean(frames.map((f) => f[i])));
  if (share(average, hz, 3000, 16_000) > 0.6 && flatness(average, hz, 3000, 9000) > 0.3) {
    return { noise: "hiss", hertz: null };
  }
  if (share(average, hz, 250, 3000) > 0.6 && flatness(average, hz, 300, 2500) > 0.3) {
    return { noise: "grind", hertz: null };
  }
  return null;
}

/** When the driver hears it. The same tone means brakes when braking, but a leak when accelerating. */
export type Moment = "braking" | "accelerating" | "bumps" | "speed";

const MEANING: Record<Noise, Partial<Record<Moment, string>>> = {
  tone: { braking: "brake_squeal", accelerating: "whistle" },
  hiss: { accelerating: "whistle" },
  hum: { speed: "hum_with_speed" },
  knock: { bumps: "suspension_knock" },
  grind: { braking: "brake_grind", speed: "hum_with_speed" },
};

/** The symptom for a noise at a moment, or null if the two do not point to one. */
export function symptomOf(noise: Noise, moment: Moment): string | null {
  return MEANING[noise][moment] ?? null;
}
