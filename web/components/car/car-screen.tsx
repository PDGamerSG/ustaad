"use client";

import { CircleCheck, RotateCcw, TriangleAlert, Unplug } from "lucide-react";
import Link from "next/link";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { FleetLine, JoinFleet } from "@/components/car/fleet-link";
import { LanguageSelect } from "@/components/language-select";
import { MicButton } from "@/components/mic-button";
import { hasMonths, RecallCard } from "@/components/recall-card";
import { SelectField } from "@/components/select-field";
import { SendToWorkshop } from "@/components/send-to-workshop";
import { severityIcon } from "@/components/severity";
import { Skeleton } from "@/components/ui/skeleton";
import { useCatalog } from "@/hooks/use-api";
import { useCar } from "@/hooks/use-car";
import { useHydrated } from "@/hooks/use-hydrated";
import { useRecalls } from "@/hooks/use-recalls";
import { useText } from "@/hooks/use-text";
import { useSpeak } from "@/hooks/use-voice";
import { type Assessment, post, type Sample, type Severity, type Understanding } from "@/lib/api";
import { PATH, SCENARIOS } from "@/lib/car-sim";
import type { Key } from "@/lib/i18n";
import { jobLink } from "@/lib/job-link";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

const REAL_CAR = "real";

const panel: Record<Severity | "ok", string> = {
  stop: "bg-destructive text-white",
  soon: "bg-marigold text-foreground",
  plan: "bg-secondary text-foreground",
  ok: "bg-dado text-white",
};

export function CarScreen() {
  const hydrated = useHydrated();
  if (!hydrated) return <main className="flex-1 bg-dado-deep" />;
  return <Screen />;
}

function Screen() {
  const t = useText();
  const { lang, variantId, set } = useApp();
  const { data: catalog } = useCatalog(lang);
  const [sourceId, setSourceId] = useState("normal");
  const [driving, setDriving] = useState(true);
  const scenario = SCENARIOS.find((s) => s.id === sourceId) ?? null;
  const carId = scenario?.variantId ?? variantId;
  const { result, latest, link, say, clear } = useCar({ variantId: carId, scenario, driving });
  const { speak } = useSpeak();

  const moving = result?.moving ?? false;
  const fleetKey = useApp((s) => s.fleetCar?.key ?? null);
  const { recalls } = useRecalls({ variantId: carId, fleetKey });
  const [hidden, setHidden] = useState<string[]>([]);
  const open = recalls.filter((r) => !hidden.includes(r.id));
  // While driving only one kind of recall may speak: every car of this model must stop.
  const mustStop = open.find((r) => r.severity === "stop" && !hasMonths(r));
  const alert =
    result?.alert ??
    (mustStop
      ? {
          severity: mustStop.severity,
          title: t("recallStop"),
          action: t("stopHelp"),
          high_voltage: mustStop.high_voltage,
        }
      : null);
  const spokenLine = alert && `${alert.title}. ${alert.action}`;
  useEffect(() => {
    if (spokenLine) void speak(spokenLine);
  }, [spokenLine, speak]);

  async function heard(text: string) {
    try {
      const u = await post<Understanding>("/understand", { text, variant_id: carId });
      if (u.symptoms.length === 0) {
        toast(t("ownerNotUnderstood"));
        return;
      }
      say(u.symptoms);
      const names = catalog?.symptoms.filter((s) => u.symptoms.includes(s.id)).map((s) => s.name);
      toast.success(t("noted", { text: names?.join(", ") ?? text }));
    } catch {
      toast.error(t("apiDown"));
    }
  }

  return (
    <main lang={lang} className="flex flex-1 flex-col bg-dado-deep text-white">
      <div className="flex min-h-16 items-center justify-between gap-4 px-5 sm:px-8">
        <span className="type-wide text-2xl">
          {moving ? "Ustaad" : <Link href="/">Ustaad</Link>}
        </span>
        <p role="status" className="flex items-center gap-2 text-lg text-white/85">
          {link === "off" && <Unplug className="size-5 text-marigold" aria-hidden />}
          {t(link === "off" ? "carNoLink" : scenario ? "carDemo" : "carLinked")}
          {catalog && `: ${catalog.variants.find((v) => v.id === carId)?.name ?? ""}`}
        </p>
      </div>

      <div className="grid flex-1 gap-4 px-5 pb-5 sm:px-8 lg:grid-cols-[1fr_24rem]">
        <div className="flex min-w-0 flex-col gap-4">
          {(alert || moving || open.length === 0) && (
            <Status
              alert={alert}
              moving={moving}
              waiting={!result && link !== "off"}
              lost={link === "off"}
            />
          )}
          {!moving &&
            open.map((r) => (
              <RecallCard key={r.id} recall={r} className="rounded-2xl p-6">
                <p className="mt-2 font-semibold">{t("recallFree")}</p>
                <SendToWorkshop
                  className="mt-4"
                  variantId={carId}
                  symptoms={[]}
                  dtcs={[]}
                  recallId={r.id}
                  fleetKey={fleetKey}
                />
                <button
                  type="button"
                  onClick={() => setHidden([...hidden, r.id])}
                  className="mt-3 min-h-11 rounded-md font-semibold underline underline-offset-4 outline-none focus-visible:outline-2 focus-visible:outline-ring"
                >
                  {t("recallHide")}
                </button>
              </RecallCard>
            ))}
          {!moving && result?.alert && <Details result={result} />}
        </div>
        <div className="flex flex-col gap-4">
          <MicButton onText={heard} className={cn("min-h-24 text-xl", alert?.severity === "soon" && "bg-white")} />
          {moving ? (
            <p className="px-2 text-lg text-white/75">{alert ? t("carDetailsLater") : ""}</p>
          ) : (
            <>
              <Readings values={latest} />
              <FleetLine carId={carId} />
              {result?.alert && <HandOver result={result} carId={carId} onClear={clear} />}
            </>
          )}
        </div>
      </div>

      <JoinFleet />
      <section
        aria-label={t("demoControls")}
        className="grid gap-3 bg-background px-5 py-4 text-foreground sm:grid-cols-[1.4fr_1fr_1fr_auto] sm:items-end sm:px-8"
      >
        <SelectField
          label={t("demoControls")}
          value={sourceId}
          options={[
            ...SCENARIOS.map((s) => ({ value: s.id, label: t(s.label) })),
            { value: REAL_CAR, label: t("simReal") },
          ]}
          onChange={(id) => {
            clear();
            setDriving(true);
            setSourceId(id);
          }}
        />
        {scenario ? (
          <div className="hidden sm:block" />
        ) : (
          <SelectField
            label={t("car")}
            value={variantId}
            options={(catalog?.variants ?? []).map((v) => ({ value: v.id, label: v.name }))}
            onChange={(id) => {
              clear();
              set({ variantId: id });
            }}
          />
        )}
        <LanguageSelect />
        {scenario && (
          <button
            type="button"
            onClick={() => setDriving(!driving)}
            className="min-h-11 rounded-lg bg-dado px-5 text-base font-semibold text-white outline-none focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-ring"
          >
            {t(driving ? "simStop" : "simDrive")}
          </button>
        )}
      </section>
    </main>
  );
}

function Status({
  alert,
  moving,
  waiting,
  lost,
}: {
  alert: Assessment["alert"];
  moving: boolean;
  waiting: boolean;
  /** No data now. An old "all is well" must not stay on the screen. */
  lost: boolean;
}) {
  const t = useText();
  if (waiting) return <Skeleton className="min-h-56 flex-1 bg-dado" />;
  const noData = lost && !alert;
  const Icon = alert ? severityIcon[alert.severity] : noData ? Unplug : CircleCheck;
  return (
    <section
      aria-live="assertive"
      className={cn(
        "flex flex-col justify-center rounded-2xl p-7 sm:p-10",
        noData ? "bg-white/10 text-white" : panel[alert?.severity ?? "ok"],
        (moving || !alert) && "min-h-72 flex-1",
      )}
    >
      <div className="flex items-start gap-5">
        <Icon className="mt-1 size-12 shrink-0 sm:size-16" aria-hidden />
        <div>
          <h1 className="type-wide text-4xl sm:text-6xl">{alert?.title ?? t(noData ? "carNoData" : "carOk")}</h1>
          <p className="mt-4 text-2xl sm:text-3xl">{alert?.action ?? t(noData ? "carNoDataHelp" : "carOkHelp")}</p>
          {alert?.high_voltage && (
            <p className="mt-4 flex items-center gap-3 text-2xl font-semibold">
              <TriangleAlert className="size-7 shrink-0" aria-hidden />
              {t("hvHelp")}
            </p>
          )}
        </div>
      </div>
    </section>
  );
}

function Details({ result }: { result: Assessment }) {
  const t = useText();
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Block title={t("carNoticed")}>
        {result.findings.map((f) => (
          <li key={f} className="py-2.5 text-lg">
            {f}
          </li>
        ))}
      </Block>
      <Block title={t("mayBe")}>
        {result.causes.map((c) => (
          <li key={c.fault_id} className="py-2.5">
            <p className="text-lg font-semibold">{c.name}</p>
            <p className="text-white/85">{c.explanation}</p>
          </li>
        ))}
      </Block>
    </div>
  );
}

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-2xl bg-dado p-6">
      <h2 className="text-white/75">{title}</h2>
      <ul className="mt-1 divide-y divide-white/20">{children}</ul>
    </section>
  );
}

function readingsOf(v: Sample["values"], t: (key: Key) => string) {
  const number = (path: string) => (typeof v[path] === "number" ? (v[path] as number) : null);
  const ending = (end: string) => Object.entries(v).filter(([path]) => path.endsWith(end));
  const rows: [Key, string][] = [];
  const coolant = number(PATH.coolant);
  if (coolant !== null) rows.push(["readCoolant", `${Math.round(coolant)} °C`]);
  const battery = number(PATH.battery);
  if (battery !== null) rows.push(["readBattery", `${battery.toFixed(1)} V`]);
  const [low, high] = [number(PATH.cellLow), number(PATH.cellHigh)];
  if (low !== null && high !== null) {
    rows.push(["readCells", `${Math.round((high - low) * 1000)} mV`]);
  }
  const pads = ending("Brake.PadWear").map(([, wear]) => Number(wear));
  if (pads.length) rows.push(["readPads", `${Math.max(...pads)}%`]);
  const tyres = ending("Tire.IsPressureLow");
  if (tyres.length) rows.push(["readTyres", t(tyres.some(([, low]) => low) ? "tyreLow" : "tyreOk")]);
  return rows;
}

function Readings({ values }: { values: Sample["values"] }) {
  const t = useText();
  const rows = readingsOf(values, t);
  if (rows.length === 0) return null;
  return (
    <dl className="divide-y divide-white/20 rounded-2xl bg-dado px-6 py-3">
      {rows.map(([key, value]) => (
        <div key={key} className="flex justify-between gap-4 py-2 text-lg">
          <dt className="text-white/85">{t(key)}</dt>
          <dd className="font-semibold tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function HandOver({
  result,
  carId,
  onClear,
}: {
  result: Assessment;
  carId: string;
  onClear: () => void;
}) {
  const t = useText();
  const fleetKey = useApp((s) => s.fleetCar?.key ?? null);
  const link = jobLink(carId, result.symptoms, result.dtcs, result.answers);
  return (
    <section className="rounded-2xl bg-white p-5 text-foreground">
      <a href={link} className="flex items-center gap-4 rounded-lg outline-offset-4">
        <QRCodeSVG value={link} size={116} title={t("scanJob")} className="shrink-0" />
        <span className="text-lg font-semibold underline-offset-4 hover:underline">
          {t("scanJob")}
        </span>
      </a>
      <SendToWorkshop
        className="mt-4"
        variantId={carId}
        symptoms={result.symptoms}
        dtcs={result.dtcs}
        answers={result.answers}
        fleetKey={fleetKey}
      />
      {result.answers.length > 0 && (
        <p className="mt-3 text-muted-foreground">
          {t("carAnswered", { n: result.answers.length })}
        </p>
      )}
      <button
        type="button"
        onClick={onClear}
        className="mt-4 flex min-h-14 w-full items-center justify-center gap-2 rounded-lg bg-secondary text-lg font-semibold outline-none focus-visible:outline-3 focus-visible:outline-ring"
      >
        <RotateCcw className="size-5" aria-hidden />
        {t("carClear")}
      </button>
    </section>
  );
}
