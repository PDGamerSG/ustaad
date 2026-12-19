"use client";

import { ArrowRight, CarFront, TriangleAlert } from "lucide-react";
import { toast } from "sonner";
import useSWR from "swr";

import { Button } from "@/components/ui/button";
import { useSignIn } from "@/components/workshop/sign-in";
import { useSession } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { type BookingStatus, type Catalog, get, type Incoming as Car, post } from "@/lib/api";
import { jobFrom } from "@/lib/job-link";
import { useApp } from "@/lib/store";

const CHECK_EVERY_MS = 15_000;

/** Cars on the way to the signed-in workshop, with the parts they will probably need. */
export function Incoming({ catalog }: { catalog: Catalog }) {
  const t = useText();
  const { lang, workshopId, newJob, set } = useApp();
  const ensureSignedIn = useSignIn();
  const { data: session } = useSession();
  const mine = session?.workshop_id === workshopId;
  const { data: cars, mutate } = useSWR<Car[]>(
    mine ? [`/workshop/bookings?lang=${lang}`, workshopId] : null,
    ([path]: [string]) => get<Car[]>(path),
    { refreshInterval: CHECK_EVERY_MS },
  );

  async function mark(car: Car, status: BookingStatus) {
    try {
      await post(`/workshop/bookings/${car.id}`, { status });
      await mutate();
      return true;
    } catch {
      toast.error(t("apiDown"));
      return false;
    }
  }

  async function open(car: Car) {
    if (!(await mark(car, "arrived"))) return;
    newJob();
    set(
      jobFrom(catalog, {
        car: car.variant_id,
        symptoms: car.symptoms,
        dtcs: car.dtcs,
        measured: car.answers,
        passportId: car.passport_id,
      }) ?? {},
    );
  }

  return (
    <section className="mt-8">
      <h2 className="flex items-center gap-2 text-xl font-semibold">
        <CarFront className="size-5" aria-hidden />
        {t("incoming")}
        {cars && ` (${cars.length})`}
      </h2>
      {!mine && (
        <Button
          variant="outline"
          className="mt-3 h-11 px-4 text-base"
          onClick={() => ensureSignedIn()}
        >
          {t("incomingSignIn")}
        </Button>
      )}
      {cars?.length === 0 && <p className="mt-2 text-muted-foreground">{t("incomingNone")}</p>}
      <ul className="mt-3 space-y-3">
        {cars?.map((car) => (
          <li key={car.id} className="rounded-lg bg-card p-4 ring-1 ring-border">
            <p className="flex flex-wrap items-baseline gap-x-3">
              <strong className="type-wide text-2xl tracking-wider" translate="no">
                {car.code}
              </strong>
              <span>{car.car}</span>
            </p>
            {car.high_voltage && (
              <p className="mt-1 flex items-center gap-2 font-semibold text-destructive">
                <TriangleAlert className="size-4" aria-hidden />
                {t("incomingHv")}
              </p>
            )}
            {car.recall && (
              <div className="mt-2 border-l-4 border-dado pl-3">
                <p className="text-sm text-muted-foreground">{t("recall")}</p>
                <p className="font-semibold">{car.recall.message}</p>
                <p className="text-muted-foreground">{car.recall.parts.join(", ")}</p>
              </div>
            )}
            <ul className="mt-2 divide-y divide-border">
              {car.expected.map((e) => (
                <li key={e.name} className="py-2">
                  <p className="flex justify-between gap-4 font-semibold">
                    {e.name}
                    <span className="tabular-nums">{Math.round(e.probability * 100)}%</span>
                  </p>
                  {e.parts.length > 0 && (
                    <p className="text-muted-foreground">{e.parts.join(", ")}</p>
                  )}
                </li>
              ))}
            </ul>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button
                variant={car.status === "part_ready" ? "default" : "outline"}
                aria-pressed={car.status === "part_ready"}
                className="h-11 px-4 text-base"
                onClick={() => mark(car, "part_ready")}
              >
                {t("partReady")}
              </Button>
              <Button
                variant={car.status === "part_ordered" ? "default" : "outline"}
                aria-pressed={car.status === "part_ordered"}
                className="h-11 px-4 text-base"
                onClick={() => mark(car, "part_ordered")}
              >
                {t("partOrdered")}
              </Button>
              <Button
                variant="secondary"
                className="ml-auto h-11 px-4 text-base"
                onClick={() => open(car)}
              >
                {t("incomingOpen")}
                <ArrowRight aria-hidden />
              </Button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
