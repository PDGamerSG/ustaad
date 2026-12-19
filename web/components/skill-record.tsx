"use client";

import { Check, Printer, Trash2 } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import useSWR from "swr";

import { ApiProblem } from "@/components/api-problem";
import { LanguageSelect } from "@/components/language-select";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { useHydrated } from "@/hooks/use-hydrated";
import { useText } from "@/hooks/use-text";
import { ApiError, get, post, type Skills } from "@/lib/api";
import { useApp } from "@/lib/store";

export function SkillRecord({ link }: { link: string }) {
  const hydrated = useHydrated();
  const t = useText();
  const lang = useApp((s) => s.lang);
  const path = `/skills/${encodeURIComponent(link)}`;
  const [deleted, setDeleted] = useState(false);
  const { data, error, mutate } = useSWR<Skills>(
    hydrated && !deleted ? `${path}?lang=${lang}` : null,
    get,
    { keepPreviousData: true, shouldRetryOnError: false },
  );

  const missing = error instanceof ApiError && error.status === 404;
  if (deleted || (missing && !data)) {
    return (
      <main lang={lang} className="mx-auto w-full max-w-3xl flex-1 px-5 py-10">
        <h1 className="type-wide text-3xl">{t(deleted ? "recordDeleted" : "recordMissing")}</h1>
      </main>
    );
  }
  if (error && !data) {
    return (
      <main lang={lang} className="mx-auto w-full max-w-3xl flex-1 px-5 py-10">
        <ApiProblem onRetry={() => mutate()} />
      </main>
    );
  }
  if (!data) {
    return (
      <main className="mx-auto w-full max-w-3xl flex-1 space-y-4 px-5 py-10">
        <Skeleton className="h-12 w-2/3" />
        <Skeleton className="h-64 w-full" />
      </main>
    );
  }

  const date = (iso: string) =>
    new Date(iso).toLocaleDateString(`${lang === "od" ? "or" : lang}-IN`, {
      month: "long",
      year: "numeric",
    });
  const join = `${location.origin}/workshop?${new URLSearchParams({ join: link })}`;
  return (
    <main lang={lang} className="mx-auto w-full max-w-3xl flex-1 px-5 py-8 sm:py-12">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-muted-foreground">{t("record")}</p>
          <h1 className="type-wide mt-1 text-3xl sm:text-5xl">{data.name}</h1>
        </div>
        <LanguageSelect className="w-40 print:hidden" />
      </div>

      <section className="mt-7 rounded-xl bg-dado p-6 text-white">
        <p className="type-wide text-2xl sm:text-3xl">{t("recordFixed", { n: data.fixed })}</p>
        <ul className="mt-3 space-y-1 text-lg">
          {data.since && <li>{t("recordSince", { date: date(data.since) })}</li>}
          {data.workshops.length > 0 && <li>{data.workshops.join(", ")}</li>}
          {data.high_voltage_fixed > 0 && (
            <li>{t("recordHv", { n: data.high_voltage_fixed })}</li>
          )}
        </ul>
      </section>

      {data.systems.length === 0 && <p className="mt-8 text-lg">{t("recordEmpty")}</p>}
      {data.systems.map((s) => (
        <section key={s.system} className="mt-9">
          <h2 className="flex items-baseline justify-between gap-4 border-b border-border pb-2 text-2xl font-bold">
            {s.system}
            <span className="text-base font-normal text-muted-foreground">
              {t("recordCover", { n: s.done.length, all: s.done.length + s.open.length })}
            </span>
          </h2>
          <ul className="mt-2 grid gap-x-8 sm:grid-cols-2">
            {s.done.map((f) => (
              <li key={f.id} className="flex items-start gap-2 py-1.5 text-lg">
                <Check className="mt-1 size-5 shrink-0 text-dado" aria-hidden />
                {f.name}
              </li>
            ))}
          </ul>
          {s.open.length > 0 && (
            <p className="mt-2 text-muted-foreground print:hidden">
              {t("recordNext")}: {s.open.map((f) => f.name).join(", ")}
            </p>
          )}
        </section>
      ))}

      <section className="mt-10 flex flex-wrap items-center gap-5 rounded-xl bg-card p-5 ring-1 ring-border print:hidden">
        <QRCodeSVG value={join} size={128} title={t("recordMove")} className="shrink-0" />
        <div className="min-w-0 flex-1">
          <h2 className="text-xl font-semibold">{t("recordMove")}</h2>
          <p className="mt-1">{t("recordMoveHelp")}</p>
        </div>
      </section>

      <div className="mt-8 flex flex-wrap gap-3 print:hidden">
        <Button variant="outline" className="h-12 px-5 text-base" onClick={() => window.print()}>
          <Printer aria-hidden />
          {t("print")}
        </Button>
        <DeleteRecord path={path} onDeleted={() => setDeleted(true)} />
      </div>
      <p className="mt-6 max-w-prose text-muted-foreground">{t("recordNote")}</p>
    </main>
  );
}

function DeleteRecord({ path, onDeleted }: { path: string; onDeleted: () => void }) {
  const t = useText();
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<"idle" | "busy" | "failed">("idle");

  async function remove() {
    setState("busy");
    try {
      await post(`${path}/forget`, {});
      onDeleted();
    } catch {
      setState("failed");
    }
  }

  return (
    <>
      <Button
        variant="destructive"
        className="h-12 px-5 text-base"
        onClick={() => {
          setState("idle");
          setOpen(true);
        }}
      >
        <Trash2 aria-hidden />
        {t("recordDelete")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="gap-5 p-6">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold">{t("recordDelete")}</DialogTitle>
            <DialogDescription className="text-base">{t("recordDeleteHelp")}</DialogDescription>
          </DialogHeader>
          {state === "failed" && (
            <p role="alert" className="font-semibold text-destructive">
              {t("apiDown")}
            </p>
          )}
          <div className="grid gap-2 sm:grid-cols-2">
            <Button variant="outline" className="h-12 text-base" onClick={() => setOpen(false)}>
              {t("recordKeep")}
            </Button>
            <Button
              className="h-12 bg-destructive text-base text-white hover:bg-destructive/90"
              disabled={state === "busy"}
              onClick={remove}
            >
              {t("recordDelete")}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
