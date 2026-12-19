"use client";

import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { type Insights, post } from "@/lib/api";

const day = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" });
const MIN_JOBS = 10;

type Props = {
  data: Insights;
  /** Runs an action once the manufacturer is signed in. */
  asBrand: (action: () => Promise<void>) => Promise<void>;
  onChange: () => void;
};

export function NoticeList({ data, asBrand, onChange }: Props) {
  if (data.notices.length === 0) return null;

  const end = (id: string) =>
    asBrand(async () => {
      try {
        await post(`/brand/notices/${id}/end`, {});
        toast.success("Notice ended");
      } catch {
        toast.error("The notice is still open. Try again.");
      }
      onChange();
    });

  return (
    <section className="mt-10">
      <h2 className="text-2xl font-bold">Notices to mechanics</h2>
      <ul className="mt-3 divide-y divide-border border-y border-border">
        {data.notices.map((n) => (
          <li key={n.id} className="grid gap-3 py-4 md:grid-cols-[1.4fr_1fr_auto] md:items-center">
            <div>
              <p className="text-lg font-semibold">{n.message}</p>
              <p className="text-muted-foreground">
                {data.names.faults[n.fault_id]}, {data.names.variants[n.variant_id]}. Sent{" "}
                {day.format(new Date(n.created_at))}
                {n.ended_at && `, ended ${day.format(new Date(n.ended_at))}`}.
              </p>
            </div>
            <div>
              <p>
                Fixed first time, 4 weeks before: {n.result.fixed_before} of {n.result.jobs_before}
              </p>
              <p className="font-semibold">
                Since the notice: {n.result.fixed_since} of {n.result.jobs_since}
              </p>
              {n.result.jobs_since < MIN_JOBS && (
                <p className="text-sm text-muted-foreground">Too few jobs to judge yet.</p>
              )}
            </div>
            {!n.ended_at && (
              <Button variant="outline" className="h-11 px-4 text-base" onClick={() => end(n.id)}>
                End notice
              </Button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
