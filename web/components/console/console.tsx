"use client";

import { Megaphone, ShieldAlert, TrendingUp } from "lucide-react";
import dynamic from "next/dynamic";
import { useRef, useState } from "react";
import useSWR from "swr";

import { ApiProblem } from "@/components/api-problem";
import { CodeDialog } from "@/components/code-dialog";
import { FixRateChart, TopFaultsChart } from "@/components/console/charts";
import { NoticeDialog, type NoticeTarget } from "@/components/console/notice-dialog";
import { NoticeList } from "@/components/console/notice-list";
import { RecallDialog } from "@/components/console/recall-dialog";
import { RecallList } from "@/components/console/recall-list";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useBrandSession } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { ApiError, type BrandSession, get, type Insights, post } from "@/lib/api";

const FaultGraph = dynamic(
  () => import("@/components/console/fault-graph").then((m) => m.FaultGraph),
  { ssr: false, loading: () => <Skeleton className="h-[30rem] w-full" /> },
);

const percent = (n: number) => `${Math.round(n * 100)}%`;

export function Console() {
  const { data, error, mutate } = useSWR<Insights>("/insights", get);
  const [chosen, setChosen] = useState<string | null>(null);
  const [target, setTarget] = useState<NoticeTarget | null>(null);
  const [recallTarget, setRecallTarget] = useState<NoticeTarget | null>(null);
  const t = useText();
  const { data: session, mutate: setSession } = useBrandSession();
  const [asking, setAsking] = useState(false);
  const afterSignIn = useRef<(() => Promise<void>) | null>(null);

  async function asBrand(action: () => Promise<void>) {
    if (session?.brand) return action();
    afterSignIn.current = action;
    setAsking(true);
  }

  const signIn = (
    <CodeDialog
      open={asking}
      title={t("brandTitle")}
      help={t("brandHelp")}
      onCode={async (code) => {
        const next = await post<BrandSession>("/session?who=brand", { code });
        await setSession(next, { revalidate: false });
      }}
      onClose={(signedIn) => {
        setAsking(false);
        if (signedIn) void afterSignIn.current?.();
        afterSignIn.current = null;
      }}
    />
  );

  if (error instanceof ApiError && error.status === 401) {
    return (
      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-10 sm:px-6">
        <h1 className="type-wide text-3xl sm:text-4xl">Field console</h1>
        <p className="mt-3 text-lg">{t("brandHelp")}</p>
        <Button
          className="mt-5 h-12 px-5 text-base"
          onClick={() =>
            asBrand(async () => {
              await mutate();
            })
          }
        >
          {t("signIn")}
        </Button>
        {signIn}
      </main>
    );
  }
  if (error && !data) {
    return (
      <main className="mx-auto w-full max-w-6xl flex-1 p-6">
        <ApiProblem onRetry={() => mutate()} />
      </main>
    );
  }
  if (!data) {
    return (
      <main className="mx-auto w-full max-w-6xl flex-1 space-y-5 p-6">
        <Skeleton className="h-12 w-1/2" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-72 w-full" />
      </main>
    );
  }

  const { names } = data;
  const live = data.jobs - data.demo_jobs;
  const faultId =
    chosen ?? data.clusters[0]?.fault_id ?? data.top_faults[0]?.fault_id ?? Object.keys(names.faults)[0];

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-8 sm:px-6 sm:py-10">
      <h1 className="type-wide text-3xl sm:text-4xl">Field console</h1>
      <p className="mt-2 text-lg text-muted-foreground">
        Last 12 weeks. {data.demo_jobs.toLocaleString("en-IN")} synthetic jobs for the demo, {live}{" "}
        closed in this app.
      </p>

      <dl className="mt-7 grid grid-cols-2 gap-y-6 border-y border-border py-5 md:grid-cols-4 md:divide-x md:divide-border md:[&>div]:px-6 md:[&>div:first-child]:pl-0">
        <Figure label="Jobs closed" value={data.jobs.toLocaleString("en-IN")} />
        <Figure label="Fixed first time" value={percent(data.fixed_rate)} />
        <Figure label="Average time per job" value={`${Math.round(data.average_minutes)} min`} />
        <Figure label="Sent to hotline" value={percent(data.handover_rate)} />
      </dl>
      {data.came_back > 0 && (
        <p className="mt-3 max-w-prose text-muted-foreground">
          {data.came_back === 1 ? "1 repair" : `${data.came_back} repairs`} did not hold: the car
          came back within 30 days with the same trouble. The graph does not learn from{" "}
          {data.came_back === 1 ? "it" : "them"}.
        </p>
      )}

      <section className="mt-10">
        <h2 className="text-2xl font-bold">Rising faults</h2>
        <p className="mt-1 max-w-prose text-muted-foreground">
          Faults that grew on one car in the last 4 weeks far beyond the 8 weeks before. Chance alone
          would raise an alarm here about 1 time in 100.
        </p>
        {data.clusters.length === 0 ? (
          <p className="mt-4 text-lg">Nothing unusual in the last 4 weeks.</p>
        ) : (
          <ul className="mt-4 space-y-3">
            {data.clusters.map((c) => (
              <li
                key={c.variant_id + c.fault_id}
                className="grid gap-5 rounded-lg bg-card p-5 ring-1 ring-border md:grid-cols-[1.2fr_1fr_auto] md:items-center"
              >
                <div>
                  <p className="flex items-center gap-2 text-xl font-bold">
                    <TrendingUp className="size-5 shrink-0 text-destructive" aria-hidden />
                    {names.faults[c.fault_id]}
                  </p>
                  <p className="mt-1">
                    {names.variants[c.variant_id]}. {percent(c.top_region_share)} of cases in{" "}
                    {names.regions[c.top_region]}.
                  </p>
                </div>
                <div className="space-y-2">
                  <Compare label="Last 4 weeks" value={c.recent} max={c.recent} strong />
                  <Compare label="Expected" value={c.expected} max={c.recent} />
                </div>
                <div className="grid gap-2">
                  {data.notices.some(
                    (n) =>
                      !n.ended_at && n.fault_id === c.fault_id && n.variant_id === c.variant_id,
                  ) ? (
                    <p className="flex items-center gap-2 font-semibold text-dado">
                      <Megaphone className="size-5" aria-hidden />
                      Notice sent
                    </p>
                  ) : (
                    <Button
                      className="h-11 px-4 text-base"
                      onClick={() =>
                        asBrand(async () =>
                          setTarget({
                            variantId: c.variant_id,
                            faultId: c.fault_id,
                            car: names.variants[c.variant_id],
                            fault: names.faults[c.fault_id],
                          }),
                        )
                      }
                    >
                      <Megaphone aria-hidden />
                      Write a notice
                    </Button>
                  )}
                  {data.recalls.some(
                    (r) =>
                      !r.ended_at && r.fault_id === c.fault_id && r.variant_id === c.variant_id,
                  ) ? (
                    <p className="flex items-center gap-2 font-semibold text-dado">
                      <ShieldAlert className="size-5" aria-hidden />
                      Recall is open
                    </p>
                  ) : (
                    <Button
                      variant="outline"
                      className="h-11 px-4 text-base"
                      onClick={() =>
                        asBrand(async () =>
                          setRecallTarget({
                            variantId: c.variant_id,
                            faultId: c.fault_id,
                            car: names.variants[c.variant_id],
                            fault: names.faults[c.fault_id],
                          }),
                        )
                      }
                    >
                      <ShieldAlert aria-hidden />
                      Start a recall
                    </Button>
                  )}
                  <Button
                    variant="outline"
                    className="h-11 text-base"
                    onClick={() => {
                      setChosen(c.fault_id);
                      document.getElementById("graph")?.scrollIntoView({ block: "start" });
                    }}
                  >
                    Show in graph
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <RecallList data={data} asBrand={asBrand} onChange={() => void mutate()} />
      <RecallDialog
        target={recallTarget}
        onClose={() => setRecallTarget(null)}
        onSent={() => void mutate()}
      />
      <NoticeList data={data} asBrand={asBrand} onChange={() => void mutate()} />
      <NoticeDialog
        target={target}
        onClose={() => setTarget(null)}
        onSent={() => void mutate()}
      />
      {signIn}

      <div className="mt-12 grid gap-12 lg:grid-cols-2">
        <section>
          <h2 className="text-2xl font-bold">Fixed first time, by week</h2>
          <div className="mt-4">
            <FixRateChart weeks={data.weeks} />
          </div>
        </section>
        <section>
          <h2 className="text-2xl font-bold">Most common faults</h2>
          <div className="mt-4">
            <TopFaultsChart data={data} />
          </div>
        </section>
      </div>

      <section className="mt-12">
        <h2 className="text-2xl font-bold">Parts used, by region</h2>
        <Table className="mt-3 text-base">
          <TableHeader>
            <TableRow>
              <TableHead>Part</TableHead>
              {Object.entries(names.regions).map(([id, name]) => (
                <TableHead key={id} className="text-right">
                  {name}
                </TableHead>
              ))}
              <TableHead className="text-right">Total</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.parts.map((p) => (
              <TableRow key={p.part_id}>
                <TableCell>{names.parts[p.part_id]}</TableCell>
                {Object.keys(names.regions).map((id) => (
                  <TableCell key={id} className="text-right tabular-nums">
                    {p.by_region[id] ?? 0}
                  </TableCell>
                ))}
                <TableCell className="text-right font-semibold tabular-nums">{p.total}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </section>

      <section id="graph" className="mt-12 scroll-mt-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-2xl font-bold">Why Ustaad says so</h2>
            <p className="mt-1 max-w-prose text-muted-foreground">
              Each percentage is how often the symptom, code or check result appears with this fault.
            </p>
          </div>
          <SelectField
            label="Fault"
            value={faultId}
            options={Object.entries(names.faults).map(([value, label]) => ({ value, label }))}
            onChange={setChosen}
            className="w-full sm:w-80"
          />
        </div>
        <div className="mt-4">
          <FaultGraph faultId={faultId} />
        </div>
      </section>
    </main>
  );
}

function Figure({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="mt-1 text-3xl font-bold">{value}</dd>
    </div>
  );
}

function Compare({
  label,
  value,
  max,
  strong,
}: {
  label: string;
  value: number;
  max: number;
  strong?: boolean;
}) {
  return (
    <div className="grid grid-cols-[6.5rem_1fr_2.5rem] items-center gap-2">
      <span className="text-sm text-muted-foreground">{label}</span>
      <span className="h-3 rounded-r bg-muted" aria-hidden>
        <span
          className={`block h-full rounded-r ${strong ? "bg-dado" : "bg-[#7fa698]"}`}
          style={{ width: `${(100 * value) / max}%` }}
        />
      </span>
      <span className="text-right font-semibold tabular-nums">{value}</span>
    </div>
  );
}
