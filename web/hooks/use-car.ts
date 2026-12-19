"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { type Assessment, post, type Sample } from "@/lib/api";
import type { Scenario } from "@/lib/car-sim";
import { useApp } from "@/lib/store";

const BRIDGE_URL = process.env.NEXT_PUBLIC_BRIDGE_URL ?? "http://127.0.0.1:8765";
const KEEP_SECONDS = 120;
const TICK_MS = 1000;
/** The demo car lives four times faster, so that nobody waits a minute for a fault. */
const DEMO_SPEED = 4;

type Window = { connected: boolean; samples: Sample[]; dtcs: string[] };
type Options = { variantId: string; scenario: Scenario | null; driving: boolean };

/** Watches a car once a second. `scenario` is null for a real car behind the bridge. */
export function useCar({ variantId, scenario, driving }: Options) {
  const lang = useApp((s) => s.lang);
  const fleetKey = useApp((s) => s.fleetCar?.key ?? null);
  const [result, setResult] = useState<Assessment | null>(null);
  const [latest, setLatest] = useState<Sample["values"]>({});
  const [link, setLink] = useState<"waiting" | "on" | "off">("waiting");

  const demo = useRef<Sample[]>([]);
  const trip = useRef<string[]>([]);
  const spoken = useRef<string[]>([]);
  const isDriving = useRef(driving);
  useEffect(() => {
    isDriving.current = driving;
  }, [driving]);

  const nextWindow = useCallback(async (): Promise<Window> => {
    if (!scenario) {
      const reply = await fetch(`${BRIDGE_URL}/window`, { signal: AbortSignal.timeout(3000) });
      if (!reply.ok) throw new Error("bridge refused");
      return reply.json();
    }
    const samples = demo.current;
    for (let i = 0; i < DEMO_SPEED; i++) {
      const t = (samples.at(-1)?.t ?? 0) + 1;
      samples.push({ t, values: scenario.values({ t, driving: isDriving.current }) });
    }
    demo.current = samples.slice(-KEEP_SECONDS);
    const t = demo.current.at(-1)!.t;
    return {
      connected: true,
      samples: demo.current,
      dtcs: scenario.dtcs({ t, driving: isDriving.current }),
    };
  }, [scenario]);

  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    demo.current = [];
    trip.current = [];
    spoken.current = [];

    async function tick() {
      try {
        const car = await nextWindow();
        if (!alive) return;
        setLatest(car.samples.at(-1)?.values ?? {});
        setLink(car.connected ? "on" : "off");
        if (car.connected) {
          const answer = await post<Assessment>("/vehicle/assess", {
            variant_id: variantId,
            samples: car.samples,
            dtcs: car.dtcs,
            symptoms: spoken.current,
            trip: trip.current,
            lang,
            fleet_key: fleetKey,
          });
          if (!alive) return;
          trip.current = answer.trip;
          setResult(answer);
        }
      } catch {
        if (alive) setLink("off");
      }
      if (alive) timer = setTimeout(tick, TICK_MS);
    }
    void tick();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [nextWindow, variantId, lang, fleetKey]);

  const say = useCallback((symptoms: string[]) => {
    spoken.current = [...new Set([...spoken.current, ...symptoms])];
  }, []);

  const clear = useCallback(() => {
    demo.current = [];
    trip.current = [];
    spoken.current = [];
    setResult(null);
  }, []);

  return { result, latest, link, say, clear };
}
