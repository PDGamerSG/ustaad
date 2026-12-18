import type { Metadata } from "next";
import { Suspense } from "react";

import { Owner } from "@/components/owner";

export const metadata: Metadata = { title: "Car owners" };

export default function Page() {
  return (
    <Suspense>
      <Owner />
    </Suspense>
  );
}
