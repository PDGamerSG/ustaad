"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { LanguageSelect } from "@/components/language-select";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useHydrated } from "@/hooks/use-hydrated";
import { useText } from "@/hooks/use-text";
import { post } from "@/lib/api";
import { useApp } from "@/lib/store";

const MAX_NAME = 60;

export function FleetStart() {
  const hydrated = useHydrated();
  const t = useText();
  const router = useRouter();
  const { lang, fleetId, set } = useApp();
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);

  async function make(body: { name: string; example?: boolean }) {
    setBusy(true);
    try {
      const { id } = await post<{ id: string }>("/fleets", body);
      if (!body.example) set({ fleetId: id });
      router.push(`/fleet/${id}`);
    } catch {
      toast.error(t("apiDown"));
      setBusy(false);
    }
  }

  if (!hydrated) {
    return (
      <main className="mx-auto w-full max-w-3xl flex-1 px-5 py-10">
        <Skeleton className="h-96 w-full" />
      </main>
    );
  }
  return (
    <main lang={lang} className="mx-auto w-full max-w-3xl flex-1 px-5 py-8 sm:py-12">
      <LanguageSelect className="w-40" />
      <h1 className="type-wide mt-7 text-3xl sm:text-5xl">{t("fleetTitle")}</h1>
      <p className="mt-4 max-w-prose text-xl text-muted-foreground">{t("fleetHelp")}</p>

      {fleetId && (
        <Link
          href={`/fleet/${fleetId}`}
          className="mt-7 flex min-h-16 items-center justify-between gap-3 rounded-xl bg-marigold px-6 text-lg font-semibold outline-none focus-visible:outline-3 focus-visible:outline-offset-3 focus-visible:outline-ring"
        >
          {t("fleetOpen")}
          <ArrowRight className="size-5" aria-hidden />
        </Link>
      )}

      <div className="mt-7 rounded-xl bg-dado p-5 sm:p-8">
        <form
          className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end"
          onSubmit={(e) => {
            e.preventDefault();
            void make({ name });
          }}
        >
          <div>
            <label htmlFor="fleet-name" className="mb-1 block text-white/85">
              {t("fleetName")}
            </label>
            <Input
              id="fleet-name"
              required
              autoComplete="off"
              maxLength={MAX_NAME}
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="h-14 bg-card text-lg md:text-lg"
            />
          </div>
          <Button
            type="submit"
            variant="secondary"
            disabled={busy || !name.trim()}
            className="h-14 px-6 text-lg font-semibold"
          >
            {t("fleetMake")}
          </Button>
        </form>
        <button
          type="button"
          disabled={busy}
          onClick={() => make({ name: t("fleetExampleName"), example: true })}
          className="mt-5 min-h-11 rounded-md text-lg font-semibold text-white underline decoration-marigold decoration-2 underline-offset-4 outline-none focus-visible:outline-2 focus-visible:outline-marigold"
        >
          {t("fleetExample")}
        </button>
      </div>
      <p className="mt-5 max-w-prose text-muted-foreground">{t("fleetPrivacy")}</p>
    </main>
  );
}
