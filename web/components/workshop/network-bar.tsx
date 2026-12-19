"use client";

import { CloudUpload, WifiOff } from "lucide-react";
import { useCallback, useEffect } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { useSignIn } from "@/components/workshop/sign-in";
import { useSession } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { get } from "@/lib/api";
import { keepApp, prepare, useNetwork } from "@/lib/offline";
import { sendQueue, useOutbox } from "@/lib/outbox";
import { useApp } from "@/lib/store";

const RETRY_MS = 20_000;

/** Prepares the phone for work without a network, and sends waiting jobs afterwards. */
export function NetworkBar() {
  const t = useText();
  const { lang, workshopId } = useApp();
  const { offline, madeAt } = useNetwork();
  const waiting = useOutbox((s) => s.jobs.filter((j) => j.workshopId === workshopId).length);
  const { data: session, mutate } = useSession();
  const ensureSignedIn = useSignIn();
  const signedIn = session?.workshop_id === workshopId;

  useEffect(() => {
    if (process.env.NODE_ENV === "production") void keepApp().catch((e) => console.warn("Not ready for offline use:", e));
  }, []);

  useEffect(() => {
    if (!offline) void prepare(lang).catch(() => {});
  }, [lang, offline]);

  // Ask again from time to time. A successful answer ends the offline state.
  useEffect(() => {
    if (!offline) return;
    const ask = () => void get("/health").then(() => mutate(), () => {});
    const timer = setInterval(ask, RETRY_MS);
    window.addEventListener("online", ask);
    return () => {
      clearInterval(timer);
      window.removeEventListener("online", ask);
    };
  }, [offline, mutate]);

  const send = useCallback(async () => {
    const { sent, refused } = await sendQueue(workshopId);
    if (sent) toast.success(t("queueSent", { n: sent }));
    if (refused) toast.error(t("queueRefused", { n: refused }));
  }, [workshopId, t]);

  useEffect(() => {
    if (!offline && signedIn && waiting > 0) void send();
  }, [offline, signedIn, waiting, send]);

  if (!offline && waiting === 0) return null;
  return (
    <div
      role="status"
      className="flex flex-wrap items-center gap-x-4 gap-y-2 bg-marigold px-5 py-3 sm:px-8 lg:mb-5 lg:rounded-xl"
    >
      {offline && (
        <p className="flex items-center gap-2 font-semibold">
          <WifiOff className="size-5 shrink-0" aria-hidden />
          {t("offline")}
          {madeAt && (
            <span className="font-normal">
              {t("offlineSince", {
                date: new Date(madeAt).toLocaleString(`${lang === "od" ? "or" : lang}-IN`, {
                  day: "numeric",
                  month: "short",
                  hour: "numeric",
                  minute: "2-digit",
                }),
              })}
            </span>
          )}
        </p>
      )}
      {waiting > 0 && (
        <p className="flex items-center gap-2">
          <CloudUpload className="size-5 shrink-0" aria-hidden />
          {t("queueWaiting", { n: waiting })}
        </p>
      )}
      {!offline && waiting > 0 && !signedIn && (
        <Button className="h-10 text-base" onClick={() => ensureSignedIn()}>
          {t("queueSignIn")}
        </Button>
      )}
    </div>
  );
}
