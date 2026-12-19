"use client";

import { Check as CheckIcon, Volume2, VolumeX, X } from "lucide-react";
import { useEffect } from "react";
import { toast } from "sonner";

import { MicButton } from "@/components/mic-button";
import { Button } from "@/components/ui/button";
import { useText } from "@/hooks/use-text";
import { useSpeak } from "@/hooks/use-voice";
import type { AnswerResult, Check } from "@/lib/api";
import { parseYesNo } from "@/lib/i18n";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

export function Question({ check, busy }: { check: Check; busy: boolean }) {
  const t = useText();
  const { answers, readAloud, set } = useApp();
  const { speak, silence } = useSpeak();

  useEffect(() => {
    if (readAloud) void speak(check.ask);
  }, [check.ask, readAloud, speak]);

  function answer(result: AnswerResult) {
    if (busy || answers.some((a) => a.check_id === check.id)) return;
    silence();
    set({ answers: [...answers, { check_id: check.id, result, ask: check.ask, ask_en: check.ask_en }] });
  }

  function heard(text: string) {
    const result = parseYesNo(text);
    if (result) answer(result);
    else toast(t("sayYesNo", { text }));
  }

  const Sound = readAloud ? Volume2 : VolumeX;
  return (
    <>
      <div className={cn("flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10", busy && "opacity-60")}>
        <div aria-live="polite">
          <h1 className="text-[1.7rem] leading-snug font-semibold text-balance sm:text-4xl sm:leading-tight">
            {check.ask}
          </h1>
          {check.ask !== check.ask_en && (
            <p lang="en" className="mt-3 text-muted-foreground">
              {check.ask_en}
            </p>
          )}
        </div>
        <section className="mt-6 max-w-prose">
          <h2 className="text-sm text-muted-foreground">
            {t("how")} ({check.minutes} {t("minutes")})
          </h2>
          <p className="mt-1 text-lg">{check.how}</p>
        </section>
        <Button
          variant="ghost"
          aria-pressed={readAloud}
          onClick={() => {
            if (readAloud) silence();
            set({ readAloud: !readAloud });
          }}
          className="mt-4 -ml-2.5 h-11 text-base"
        >
          <Sound className="size-5" aria-hidden />
          {t("readAloud")}
        </Button>
      </div>

      <div className="sticky bottom-0 z-10 grid gap-3 bg-dado p-4 sm:p-8">
        <div className="grid grid-cols-2 gap-3">
          <BigButton onClick={() => answer("yes")} disabled={busy}>
            <CheckIcon className="size-7" aria-hidden />
            {t("yes")}
          </BigButton>
          <BigButton onClick={() => answer("no")} disabled={busy}>
            <X className="size-7" aria-hidden />
            {t("no")}
          </BigButton>
        </div>
        <MicButton onText={heard} />
        <Button
          variant="ghost"
          onClick={() => answer("skip")}
          disabled={busy}
          className="h-12 text-base text-white hover:bg-dado-deep hover:text-white"
        >
          {t("cannot")}
        </Button>
      </div>
    </>
  );
}

function BigButton(props: React.ComponentProps<"button">) {
  return (
    <button
      type="button"
      className="flex min-h-20 sm:min-h-24 items-center justify-center gap-2 rounded-xl bg-white text-2xl font-bold transition-transform duration-100 outline-none focus-visible:outline-3 focus-visible:outline-offset-3 focus-visible:outline-marigold active:scale-[0.97] disabled:opacity-60"
      {...props}
    />
  );
}
