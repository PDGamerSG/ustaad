import { describe, expect, it } from "vitest";

import { listen, spectrum, symptomOf } from "@/lib/sound";

const RATE = 48_000;
const SECONDS = 4;

function numbers(seed: number) {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
}

type Sound = (t: number, i: number) => number;
const make = (sound: Sound, rate = RATE) =>
  Float32Array.from({ length: SECONDS * rate }, (_, i) => sound(i / rate, i));
const sine = (f: number, t: number) => Math.sin(2 * Math.PI * f * t);

/** Engine and road: low rumble plus weak noise. */
function background(seed: number, level = 1): Sound {
  const random = numbers(seed);
  let rumble = 0;
  return () => {
    const white = random() * 2 - 1;
    rumble = 0.98 * rumble + 0.02 * white;
    return level * (rumble * 0.5 + white * 0.004);
  };
}

/** Noise between two limits, by two simple filters. */
function band(seed: number, low: number, high: number): Sound {
  const random = numbers(seed);
  const [a, b] = [1 - Math.exp((-2 * Math.PI * high) / RATE), 1 - Math.exp((-2 * Math.PI * low) / RATE)];
  let [l1, l2, h1, h2] = [0, 0, 0, 0];
  return () => {
    l1 += a * (random() * 2 - 1 - l1);
    l2 += a * (l1 - l2);
    h1 += b * (l2 - h1);
    h2 += b * (l2 - h1 - h2);
    return l2 - h1 - h2;
  };
}

/** Something like speech: harmonics of a moving pitch, in syllables. */
function voice(seed: number, pitch: number): Sound {
  const random = numbers(seed);
  const turns = Array.from({ length: 40 }, () => random());
  let phase = 0;
  return (t) => {
    const at = t * 4;
    const k = Math.floor(at);
    const bend = turns[k % 40] + (turns[(k + 1) % 40] - turns[k % 40]) * (at - k);
    phase += (pitch * (0.75 + 0.6 * bend)) / RATE;
    const syllable = Math.max(0, Math.sin(Math.PI * (at - k))) * (turns[(k + 7) % 40] > 0.2 ? 1 : 0);
    let out = 0;
    for (let h = 1; h <= 12; h++) out += Math.sin(2 * Math.PI * h * phase) / h;
    return 0.12 * syllable * out;
  };
}

const mix = (...sounds: Sound[]): Sound => (t, i) => sounds.reduce((sum, s) => sum + s(t, i), 0);

describe("the spectrum", () => {
  it("puts a tone in the right place", () => {
    const mags = spectrum(make((t) => sine(3000, t)).subarray(0, 4096));
    expect(Math.abs(mags.indexOf(Math.max(...mags)) * (RATE / 4096) - 3000)).toBeLessThan(12);
  });
});

describe("car noises, with engine and road behind them", () => {
  it.each([1500, 2600, 3800, 5200, 7500])("hears a squeal or whistle at %i Hz", (f) => {
    const heard = listen(make(mix((t) => 0.03 * sine(f, t), background(f))), RATE);
    expect(heard?.noise).toBe("tone");
    expect(Math.abs(heard!.hertz! - f)).toBeLessThanOrEqual(60);
  });

  it.each([110, 180, 320, 480])("hears the hum of a bearing at %i Hz", (f) => {
    const hum = (t: number) => 0.08 * (sine(f, t) + 0.3 * sine(2 * f, t));
    expect(listen(make(mix(hum, background(f, 0.6))), RATE)?.noise).toBe("hum");
  });

  it.each([1.5, 3, 8])("hears %d knocks in a second", (perSecond) => {
    const knock = (t: number) => {
      const since = t % (1 / perSecond);
      return 0.5 * Math.exp(-since * 90) * sine(260, since);
    };
    expect(listen(make(mix(knock, background(5, 0.5))), RATE)?.noise).toBe("knock");
  });

  it("hears a leak hiss and worn metal grind", () => {
    const hiss = band(3, 4500, 14_000);
    expect(listen(make(mix((t, i) => 0.3 * hiss(t, i), background(4, 0.4))), RATE)?.noise).toBe("hiss");
    const grind = band(8, 500, 1800);
    expect(listen(make((t, i) => 0.5 * grind(t, i)), RATE)?.noise).toBe("grind");
  });

  it("works with the sample rate of other phones", () => {
    expect(listen(make((t) => 0.1 * sine(2600, t), 44_100), 44_100)?.noise).toBe("tone");
  });
});

describe("sounds that are not a fault", () => {
  it("stays silent in a quiet room and after a very short recording", () => {
    expect(listen(make(background(1, 0.02)), RATE)).toBeNull();
    expect(listen(make((t) => sine(3000, t)).subarray(0, RATE), RATE)).toBeNull();
  });

  it("does not take normal engine and road noise for a fault", () => {
    for (let seed = 1; seed <= 20; seed++) {
      expect(listen(make(background(seed * 97)), RATE)).toBeNull();
    }
  });

  it("does not take a voice for a fault", () => {
    const wrong = [];
    for (let seed = 1; seed <= 60; seed++) {
      const heard = listen(make(mix(voice(seed * 31, 90 + 3 * seed), background(seed, 0.3))), RATE);
      if (heard) wrong.push([seed, heard.noise]);
    }
    expect(wrong).toEqual([]);
  }, 20_000);
});

it("needs the moment to name a symptom", () => {
  expect(symptomOf("tone", "braking")).toBe("brake_squeal");
  expect(symptomOf("tone", "accelerating")).toBe("whistle");
  expect(symptomOf("knock", "braking")).toBeNull();
});
