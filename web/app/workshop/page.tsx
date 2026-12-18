import type { Metadata } from "next";
import { Suspense } from "react";

import { Workshop } from "@/components/workshop/workshop";

export const metadata: Metadata = { title: "Workshop" };

export default function Page() {
  return (
    <Suspense>
      <Workshop />
    </Suspense>
  );
}
