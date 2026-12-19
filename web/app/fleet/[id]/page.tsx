import type { Metadata } from "next";
import { Suspense } from "react";

import { FleetBoard } from "@/components/fleet/board";

export const metadata: Metadata = {
  title: "Fleet",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

async function Content({ params }: { params: Promise<{ id: string }> }) {
  return <FleetBoard id={(await params).id} />;
}

export default function Page({ params }: PageProps<"/fleet/[id]">) {
  return (
    <Suspense>
      <Content params={params} />
    </Suspense>
  );
}
