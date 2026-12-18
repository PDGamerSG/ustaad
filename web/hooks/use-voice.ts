"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { useHealth } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { post } from "@/lib/api";
import { useApp } from "@/lib/store";

const MAX_RECORDING_MS = 28_000; // speech providers accept up to 30 seconds

type Recognition = {
  lang: string;
  interimResults: boolean;
  start: () => void;
  stop: () => void;
  onresult: (event: { results: { 0: { transcript: string } }[] }) => void;
  onerror: (event: { error: string }) => void;
  onend: () => void;
};

function browserRecognition(): (new () => Recognition) | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as Record<string, new () => Recognition>;
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

/** Records speech. Uses the API when it has a speech key, else the browser. */
export function useListen(onText: (text: string) => void) {
  const { data: health } = useHealth();
  const lang = useApp((s) => s.lang);
  const t = useText();
  const [state, setState] = useState<"idle" | "listening" | "working">("idle");
  const stopper = useRef<(() => void) | null>(null);
  const handler = useRef(onText);
  useEffect(() => {
    handler.current = onText;
  });
  useEffect(() => () => stopper.current?.(), []);

  const listenWithApi = useCallback(async () => {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const recorder = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    const timer = setTimeout(() => recorder.stop(), MAX_RECORDING_MS);
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = async () => {
      clearTimeout(timer);
      stream.getTracks().forEach((track) => track.stop());
      stopper.current = null;
      setState("working");
      try {
        const type = recorder.mimeType || "audio/webm";
        const form = new FormData();
        form.set("lang", lang);
        form.set("audio", new Blob(chunks, { type }), `speech.${type.includes("mp4") ? "mp4" : "webm"}`);
        handler.current((await post<{ text: string }>("/voice/transcribe", form)).text);
      } catch {
        toast.error(t("noSpeech"));
      } finally {
        setState("idle");
      }
    };
    stopper.current = () => recorder.state !== "inactive" && recorder.stop();
    recorder.start();
    setState("listening");
  }, [lang, t]);

  const listenWithBrowser = useCallback(() => {
    const Recognition = browserRecognition();
    if (!Recognition) {
      toast.error(t("noMic"));
      return;
    }
    const recognition = new Recognition();
    recognition.lang = `${lang === "od" ? "or" : lang}-IN`;
    recognition.interimResults = false;
    recognition.onresult = (e) => handler.current(e.results[0][0].transcript);
    recognition.onerror = (e) => {
      if (e.error === "not-allowed") toast.error(t("micBlocked"));
      else if (e.error === "no-speech") toast.error(t("noSpeech"));
      else if (e.error !== "aborted") toast.error(t("noMic"));
    };
    recognition.onend = () => {
      stopper.current = null;
      setState("idle");
    };
    stopper.current = () => recognition.stop();
    recognition.start();
    setState("listening");
  }, [lang, t]);

  const toggle = useCallback(async () => {
    if (stopper.current) {
      stopper.current();
      return;
    }
    window.speechSynthesis?.cancel();
    try {
      if (health?.can_listen) await listenWithApi();
      else listenWithBrowser();
    } catch {
      toast.error(t("micBlocked"));
      setState("idle");
    }
  }, [health, listenWithApi, listenWithBrowser, t]);

  return { state, toggle };
}

/** Reads text aloud. Stops the previous text first. */
export function useSpeak() {
  const { data: health } = useHealth();
  const lang = useApp((s) => s.lang);
  const audio = useRef<HTMLAudioElement | null>(null);
  const turn = useRef(0);

  const silence = useCallback(() => {
    turn.current += 1;
    audio.current?.pause();
    window.speechSynthesis?.cancel();
  }, []);
  useEffect(() => silence, [silence]);

  const speak = useCallback(
    async (text: string) => {
      silence();
      const mine = turn.current;
      if (health?.can_speak) {
        try {
          const clip = await post<{ audio: string; mime: string }>("/voice/speak", { text, lang });
          if (mine !== turn.current) return;
          audio.current = new Audio(`data:${clip.mime};base64,${clip.audio}`);
          await audio.current.play();
          return;
        } catch {
          // Fall through to the browser voice.
        }
      }
      if (mine !== turn.current || !window.speechSynthesis) return;
      const speech = new SpeechSynthesisUtterance(text);
      speech.lang = `${lang === "od" ? "or" : lang}-IN`;
      window.speechSynthesis.speak(speech);
    },
    [health, lang, silence],
  );

  return { speak, silence };
}
