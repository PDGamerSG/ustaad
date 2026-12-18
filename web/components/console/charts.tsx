"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  XAxis,
  YAxis,
} from "recharts";

import { type ChartConfig, ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart";
import type { Insights } from "@/lib/api";

const day = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" });

const rateConfig = { rate: { label: "Fixed first time", color: "var(--dado)" } } satisfies ChartConfig;
const countConfig = { count: { label: "Jobs", color: "var(--dado)" } } satisfies ChartConfig;

export function FixRateChart({ weeks }: { weeks: Insights["weeks"] }) {
  const rows = weeks.map((w) => ({
    week: day.format(new Date(w.start)),
    rate: w.fixed_rate === null ? null : Math.round(w.fixed_rate * 100),
  }));
  return (
    <ChartContainer config={rateConfig} className="aspect-auto h-64 w-full text-sm">
      <LineChart data={rows} margin={{ left: 0, right: 12, top: 8 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="week" tickLine={false} axisLine={false} minTickGap={28} tickMargin={8} />
        <YAxis
          domain={[0, 100]}
          ticks={[0, 25, 50, 75, 100]}
          tickFormatter={(v) => `${v}%`}
          tickLine={false}
          axisLine={false}
          width={44}
        />
        <ChartTooltip
          content={<ChartTooltipContent labelFormatter={(label) => `Week from ${label}`} />}
        />
        <Line
          dataKey="rate"
          stroke="var(--color-rate)"
          strokeWidth={2}
          dot={false}
          activeDot={{ r: 5, stroke: "var(--wall)", strokeWidth: 2 }}
          isAnimationActive={false}
        />
      </LineChart>
    </ChartContainer>
  );
}

export function TopFaultsChart({ data }: { data: Insights }) {
  const rows = data.top_faults.map((f) => ({
    name: data.names.faults[f.fault_id],
    count: f.count,
  }));
  return (
    <ChartContainer config={countConfig} className="aspect-auto h-72 w-full text-sm">
      <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 32 }} barCategoryGap={6}>
        <XAxis type="number" hide />
        <YAxis
          type="category"
          dataKey="name"
          width={168}
          tickLine={false}
          axisLine={false}
          interval={0}
        />
        <ChartTooltip cursor={{ fill: "var(--muted)" }} content={<ChartTooltipContent />} />
        <Bar dataKey="count" fill="var(--color-count)" radius={[0, 4, 4, 0]} barSize={16} isAnimationActive={false}>
          <LabelList dataKey="count" position="right" className="fill-foreground" />
        </Bar>
      </BarChart>
    </ChartContainer>
  );
}
