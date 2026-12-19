/** A pretend car for the demo. It sends the same signals, with the same names, as a real one. */

import type { Sample } from "@/lib/api";
import type { Key } from "@/lib/i18n";

const ENGINE = "Vehicle.Powertrain.CombustionEngine";
const CELLS = "Vehicle.Powertrain.TractionBattery.CellVoltage";
const WHEEL = "Vehicle.Chassis.Axle";

export const PATH = {
  speed: "Vehicle.Speed",
  rpm: `${ENGINE}.Speed`,
  coolant: `${ENGINE}.EngineCoolant.Temperature`,
  coolantLevel: `${ENGINE}.EngineCoolant.Level`,
  oil: `${ENGINE}.EngineOil.PressureStatus`,
  throttle: `${ENGINE}.TPS`,
  intake: `${ENGINE}.MAP`,
  battery: "Vehicle.LowVoltageBattery.CurrentVoltage",
  cellLow: `${CELLS}.Min`,
  cellHigh: `${CELLS}.Max`,
  pad: `${WHEEL}.Row1.Wheel.Left.Brake.PadWear`,
  tyre: `${WHEEL}.Row2.Wheel.Left.Tire.IsPressureLow`,
} as const;

type Values = Sample["values"];
type Moment = { t: number; driving: boolean };

export type Scenario = {
  id: string;
  label: Key;
  variantId: string;
  values: (m: Moment) => Values;
  dtcs: (m: Moment) => string[];
};

const wave = (t: number, size: number) => Math.sin(t / 3) * size;

function petrol({ t, driving }: Moment): Values {
  return {
    [PATH.speed]: driving ? Math.round(56 + wave(t, 6)) : 0,
    [PATH.rpm]: driving ? Math.round(2100 + wave(t, 150)) : 800,
    [PATH.throttle]: driving ? 22 : 0,
    [PATH.intake]: driving ? 70 : 35,
    [PATH.coolant]: 92,
    [PATH.coolantLevel]: "NORMAL",
    [PATH.oil]: "NORMAL",
    [PATH.battery]: 14.1,
    [PATH.pad]: 38,
    [PATH.tyre]: false,
  };
}

const none = () => [];

export const SCENARIOS: Scenario[] = [
  { id: "normal", label: "simNormal", variantId: "duster-13t", values: petrol, dtcs: none },
  {
    id: "hot",
    label: "simHot",
    variantId: "triber-10",
    values: (m) => ({
      ...petrol(m),
      [PATH.coolant]: Math.round(Math.min(123, 94 + m.t * 0.8)),
      [PATH.coolantLevel]: m.t > 35 ? "LOW" : "NORMAL",
    }),
    dtcs: ({ t }) => (t > 45 ? ["P0217"] : []),
  },
  {
    id: "charge",
    label: "simCharge",
    variantId: "kwid-10",
    values: (m) => ({
      ...petrol(m),
      [PATH.battery]: Math.round(Math.max(11.8, 14 - m.t * 0.12) * 10) / 10,
    }),
    dtcs: ({ t }) => (t > 50 ? ["P0562"] : []),
  },
  {
    id: "turbo",
    label: "simTurbo",
    variantId: "duster-13t",
    values: (m) => ({
      ...petrol(m),
      ...(m.driving && { [PATH.throttle]: 92, [PATH.rpm]: 3100, [PATH.intake]: 99 }),
    }),
    dtcs: ({ t }) => (t > 20 ? ["P0299"] : []),
  },
  {
    id: "tyre",
    label: "simTyre",
    variantId: "kiger-10",
    values: (m) => ({ ...petrol(m), [PATH.tyre]: m.t > 15 }),
    dtcs: none,
  },
  {
    id: "cells",
    label: "simCells",
    variantId: "kiger-ev",
    values: ({ t, driving }) => ({
      [PATH.speed]: driving ? Math.round(48 + wave(t, 5)) : 0,
      [PATH.battery]: 13.8,
      [PATH.cellLow]: 3.61,
      [PATH.cellHigh]: 3.79,
      [PATH.pad]: 20,
      [PATH.tyre]: false,
    }),
    dtcs: ({ t }) => (t > 20 ? ["P0A7F"] : []),
  },
];
