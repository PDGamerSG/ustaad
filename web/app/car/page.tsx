import type { Metadata } from "next";

import { CarScreen } from "@/components/car/car-screen";

export const metadata: Metadata = { title: "In the car" };

export default function Page() {
  return <CarScreen />;
}
