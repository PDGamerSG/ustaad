import type { Metadata } from "next";

import { FleetStart } from "@/components/fleet/start";

export const metadata: Metadata = { title: "Fleets" };

export default function Page() {
  return <FleetStart />;
}
