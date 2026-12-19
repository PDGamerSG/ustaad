"use client";

import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { type Insights, post } from "@/lib/api";
import { month } from "@/lib/time";

const day = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" });

type Props = {
  data: Insights;
  /** Runs an action once the manufacturer is signed in. */
  asBrand: (action: () => Promise<void>) => Promise<void>;
  onChange: () => void;
};

function months(from: string | null, to: string | null) {
  if (from && to) return `Built ${month(from, "en")} to ${month(to, "en")}`;
  if (from) return `Built from ${month(from, "en")}`;
  return to ? `Built until ${month(to, "en")}` : "Every car";
}

export function RecallList({ data, asBrand, onChange }: Props) {
  if (data.recalls.length === 0) return null;

  const end = (id: string) =>
    asBrand(async () => {
      try {
        await post(`/brand/recalls/${id}/end`, {});
        toast.success("Recall ended");
      } catch {
        toast.error("The recall is still open. Try again.");
      }
      onChange();
    });

  return (
    <section className="mt-10">
      <h2 className="text-2xl font-bold">Recalls</h2>
      <p className="mt-1 max-w-prose text-muted-foreground">
        Counted on cars with a service passport. Cars that no workshop has seen are not in these
        numbers. Recall work does not count as a fault, so it does not change what Ustaad learns.
      </p>
      <ul className="mt-3 divide-y divide-border border-y border-border">
        {data.recalls.map((r) => {
          const settled = r.done + r.not_affected;
          return (
            <li key={r.id} className="grid gap-3 py-4 md:grid-cols-[1.4fr_1fr_auto] md:items-center">
              <div>
                <p className="text-lg font-semibold">{r.message}</p>
                <p className="text-muted-foreground">
                  {data.names.faults[r.fault_id]}, {data.names.variants[r.variant_id]}.{" "}
                  {months(r.built_from, r.built_to)}. Started {day.format(new Date(r.created_at))}
                  {r.ended_at && `, ended ${day.format(new Date(r.ended_at))}`}.
                </p>
              </div>
              <div>
                <p className="font-semibold">
                  Settled: {settled} of {r.cars} known cars
                </p>
                <div className="mt-1 h-3 rounded-r bg-muted" aria-hidden>
                  <div
                    className="h-full rounded-r bg-dado"
                    style={{ width: `${r.cars ? (100 * settled) / r.cars : 0}%` }}
                  />
                </div>
                <p className="mt-1 text-sm text-muted-foreground">
                  Done: {r.done}. Not affected: {r.not_affected}.
                </p>
              </div>
              {!r.ended_at && (
                <Button variant="outline" className="h-11 px-4 text-base" onClick={() => end(r.id)}>
                  End recall
                </Button>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
