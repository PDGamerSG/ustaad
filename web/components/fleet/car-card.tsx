"use client";

import { Check, FileText, Send, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { bookingLine } from "@/components/booking-status";
import { Confirm } from "@/components/fleet/confirm";
import { PROBLEMS, statusText } from "@/components/fleet/status";
import { RecallCard } from "@/components/recall-card";
import { SelectField } from "@/components/select-field";
import { SeverityLabel } from "@/components/severity";
import { Button } from "@/components/ui/button";
import { useCatalog } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { ApiError, type Booking, type FleetCar, money, post, type Severity } from "@/lib/api";
import { ago } from "@/lib/time";
import { useApp } from "@/lib/store";

type Props = { car: FleetCar; now: number; path: string; onChange: () => Promise<void> };

export function CarCard({ car, now, path, onChange }: Props) {
  const t = useText();
  const lang = useApp((s) => s.lang);
  const problem = PROBLEMS.includes(car.status);
  const seen = car.seen_at && t("fleetSeen", { time: ago(car.seen_at, now, lang) });

  const tools = (
    <div className="flex flex-wrap gap-2">
      <Link
        href={`/passport/${car.passport_id}`}
        className="inline-flex min-h-11 items-center gap-2 rounded-md px-2 font-semibold text-dado underline underline-offset-4 outline-none focus-visible:outline-2 focus-visible:outline-ring"
      >
        <FileText className="size-4" aria-hidden />
        {t("passport")}
      </Link>
      <Confirm
        quiet
        label={t("fleetRemove")}
        help={t("fleetRemoveHelp", { name: car.label })}
        onConfirm={async () => {
          await post(`${path}/cars/${car.id}/remove`, {});
          await onChange();
        }}
      />
    </div>
  );

  if (!problem) {
    return (
      <li id={car.id} className="flex scroll-mt-4 flex-wrap items-center gap-x-6 gap-y-2 py-4">
        <div className="min-w-0 flex-1 basis-56">
          <p className="text-lg font-semibold">{car.label}</p>
          <p className="text-muted-foreground">{car.car}</p>
        </div>
        <div className="basis-48">
          <p className="font-semibold">{t(statusText[car.status])}</p>
          {seen && <p className="text-muted-foreground">{seen}</p>}
        </div>
        {tools}
      </li>
    );
  }

  async function repaired() {
    try {
      await post(`${path}/cars/${car.id}/repaired`, {});
      await onChange();
    } catch {
      toast.error(t("apiDown"));
    }
  }

  return (
    <li
      id={car.id}
      className="grid scroll-mt-4 gap-x-8 gap-y-5 rounded-xl bg-card p-5 ring-1 ring-border sm:p-6 md:grid-cols-[1.4fr_1fr]"
    >
      <div>
        <h2 className="type-wide text-2xl">{car.label}</h2>
        <p className="text-muted-foreground">
          {car.car}
          {car.since && `. ${t("fleetSince", { time: ago(car.since, now, lang) })}`}
        </p>
        <SeverityLabel severity={car.status as Severity} className="mt-3 text-xl">
          {t(statusText[car.status])}
        </SeverityLabel>
        {car.high_voltage && (
          <p className="mt-2 flex items-center gap-2 font-semibold text-destructive">
            <TriangleAlert className="size-5 shrink-0" aria-hidden />
            {t("hvHelp")}
          </p>
        )}
        {car.recalls.map((r) => (
          <RecallCard key={r.id} recall={r} className="mt-4 p-4" />
        ))}
        <dl className="mt-4 space-y-3 text-lg">
          {car.signs.length > 0 && (
            <div>
              <dt className="text-sm text-muted-foreground">{t("carNoticed")}</dt>
              <dd>{car.signs.join(", ")}</dd>
            </div>
          )}
          {car.causes.length > 0 && (
            <div>
              <dt className="text-sm text-muted-foreground">{t("mayBe")}</dt>
              <dd className="font-semibold">{car.causes.map((c) => c.name).join(", ")}</dd>
            </div>
          )}
          {car.cost_low !== null && car.cost_high !== null && (
            <div>
              <dt className="text-sm text-muted-foreground">{t("cost")}</dt>
              <dd className="tabular-nums">
                {car.cost_low === car.cost_high
                  ? money(car.cost_low)
                  : `${money(car.cost_low)} – ${money(car.cost_high)}`}
              </dd>
            </div>
          )}
        </dl>
      </div>
      <div className="flex flex-col gap-4">
        <Workshop car={car} path={path} onChange={onChange} />
        {car.signs.length > 0 && (
          <Button variant="outline" className="h-12 text-base" onClick={repaired}>
            <Check aria-hidden />
            {t("fleetRepaired")}
          </Button>
        )}
        {seen && <p className="text-sm text-muted-foreground">{seen}</p>}
      </div>
      <div className="border-t border-border pt-3 md:col-span-2">{tools}</div>
    </li>
  );
}

function Workshop({ car, path, onChange }: Omit<Props, "now">) {
  const t = useText();
  const lang = useApp((s) => s.lang);
  const { data: catalog } = useCatalog(lang);
  const [workshop, setWorkshop] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const regions = new Map(catalog?.regions.map((r) => [r.id, r.name]));

  if (car.booking) {
    return (
      <div className="rounded-lg bg-secondary p-4">
        <p className="font-semibold">{car.booking.workshop}</p>
        <p>{t(bookingLine[car.booking.status])}</p>
        <p className="mt-2 text-sm text-muted-foreground">{t("bookCode")}</p>
        <p className="type-wide text-3xl tracking-widest" translate="no">
          {car.booking.code}
        </p>
      </div>
    );
  }

  async function send() {
    setBusy(true);
    try {
      await post<Booking>(`${path}/cars/${car.id}/booking`, { workshop_id: workshop });
      await onChange();
    } catch (error) {
      const full = error instanceof ApiError && error.status === 429;
      toast.error(t(full ? "bookFull" : "apiDown"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-3">
      <SelectField
        label={t("bookWhere")}
        value={workshop}
        placeholder={t("bookChoose")}
        options={(catalog?.workshops ?? []).map((w) => ({
          value: w.id,
          label: `${w.name}, ${regions.get(w.region) ?? ""}`,
        }))}
        onChange={setWorkshop}
      />
      <Button
        onClick={send}
        disabled={!workshop || busy}
        className="min-h-12 text-base font-semibold"
      >
        <Send aria-hidden />
        {t("fleetSend")}
      </Button>
    </div>
  );
}
