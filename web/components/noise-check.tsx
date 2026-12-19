"use client";

import { AudioLines, Ear } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useText } from "@/hooks/use-text";
import type { Key } from "@/lib/i18n";
import { type Heard, listen, type Moment, type Noise, symptomOf } from "@/lib/sound";
import { cn } from "@/lib/utils";

const LISTEN_MS = 5000;
const BARS = 28;

const noiseText: Record<Noise, Key> = {
  tone: "noiseTone",
  hum: "noiseHum",
  knock: "noiseKnock",
  hiss: "noiseHiss",
  grind: "noiseGrind",
};
const moments: { id: Moment; label: Key }[] = [
  { id: "braking", label: "whenBraking" },
  { id: "accelerating", label: "whenAccelerating" },
  { id: "bumps", label: "whenBumps" },
  { id: "speed", label: "whenSpeed" },
];

type Props = {
  /** Symptoms that can occur in the chosen car. */
  known: string[];
  onSymptom: (symptom: string) => void;
  className?: string;
};

/** The phone listens to a noise, names its type, and asks when it is heard. */
export function NoiseCheck({ known, onSymptom, className }: Props) {
  const t = useText();
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        type="button"
        variant="outline"
        className={cn("h-12 px-4 text-base", className)}
        onClick={() => setOpen(true)}
      >
        <Ear className="size-5" aria-hidden />
        {t("noiseOpen")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="gap-5 p-6">
          {open && (
            <Listener
              known={known}
              onSymptom={(symptom) => {
                onSymptom(symptom);
                setOpen(false);
              }}
            />
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}

type State = "ready" | "listening" | "blocked" | { heard: Heard };

function Listener({ known, onSymptom }: Omit<Props, "className">) {
  const t = useText();
  const [state, setState] = useState<State>("ready");
  const bars = useRef<HTMLDivElement>(null);
  const stop = useRef<() => void>(() => {});
  useEffect(() => () => stop.current(), []);

  async function start() {
    let stream: MediaStream;
    try {
      // Phones clean up voices. That would remove exactly the noise we want.
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      });
    } catch {
      setState("blocked");
      return;
    }
    const context = new AudioContext();
    const analyser = new AnalyserNode(context, { fftSize: 256, smoothingTimeConstant: 0.6 });
    context.createMediaStreamSource(stream).connect(analyser);
    const recorder = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    let cancelled = false;
    let frame = 0;

    const levels = new Uint8Array(analyser.frequencyBinCount);
    const draw = () => {
      analyser.getByteFrequencyData(levels);
      [...(bars.current?.children ?? [])].forEach((bar, i) => {
        const level = levels[Math.floor((i / BARS) ** 1.6 * levels.length)] / 255;
        (bar as HTMLElement).style.transform = `scaleY(${Math.max(0.04, level)})`;
      });
      frame = requestAnimationFrame(draw);
    };
    const timer = setTimeout(() => recorder.stop(), LISTEN_MS);
    const release = () => {
      clearTimeout(timer);
      cancelAnimationFrame(frame);
      stream.getTracks().forEach((track) => track.stop());
    };
    stop.current = () => {
      cancelled = true;
      release();
      if (context.state !== "closed") void context.close();
    };

    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = async () => {
      release();
      if (cancelled) return;
      let heard: Heard = null;
      try {
        const sound = await context.decodeAudioData(await new Blob(chunks).arrayBuffer());
        // The first moments hold the tap on the screen.
        const skip = Math.round(sound.sampleRate * 0.4);
        heard = listen(sound.getChannelData(0).subarray(skip), sound.sampleRate);
      } catch {
        // A recording that cannot be read is the same as hearing nothing.
      }
      if (cancelled) return;
      await context.close();
      setState({ heard });
    };
    recorder.start();
    setState("listening");
    draw();
  }

  const heard = typeof state === "object" ? state.heard : null;
  const choices = heard
    ? moments.flatMap((m) => {
        const symptom = symptomOf(heard.noise, m.id);
        return symptom && known.includes(symptom) ? [{ ...m, symptom }] : [];
      })
    : [];

  return (
    <>
      <DialogHeader>
        <DialogTitle className="text-2xl font-bold">{t("noiseOpen")}</DialogTitle>
        <DialogDescription className="text-base">{t("noiseHelp")}</DialogDescription>
      </DialogHeader>

      {state === "listening" && (
        <div role="status">
          <div ref={bars} className="flex h-28 items-center gap-1" aria-hidden>
            {Array.from({ length: BARS }, (_, i) => (
              <span key={i} className="h-full flex-1 rounded-sm bg-dado" />
            ))}
          </div>
          <p className="mt-3 text-center text-lg font-semibold">{t("noiseListening")}</p>
        </div>
      )}

      {state === "blocked" && (
        <p role="alert" className="font-semibold text-destructive">
          {t("micBlocked")}
        </p>
      )}

      {typeof state === "object" && (
        <div role="status">
          <p className="text-xl font-semibold">
            {heard ? t(noiseText[heard.noise]) : t("noiseNone")}
            {heard?.hertz && (
              <span className="font-normal text-muted-foreground"> ({heard.hertz} Hz)</span>
            )}
          </p>
          {heard && choices.length === 0 && <p className="mt-2">{t("noiseNone")}</p>}
          {choices.length > 0 && (
            <>
              <p className="mt-4">{t("noiseWhen")}</p>
              <div className="mt-2 grid gap-2">
                {choices.map((c) => (
                  <Button
                    key={c.id}
                    variant="secondary"
                    className="h-14 justify-start px-5 text-lg font-semibold"
                    onClick={() => onSymptom(c.symptom)}
                  >
                    {t(c.label)}
                  </Button>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {state !== "listening" && (
        <Button
          variant={choices.length ? "outline" : "default"}
          className="h-14 text-lg font-semibold"
          onClick={start}
        >
          <AudioLines className="size-5" aria-hidden />
          {t(state === "ready" ? "noiseStart" : "noiseAgain")}
        </Button>
      )}
    </>
  );
}
