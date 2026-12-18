import type { Metadata } from "next";
import { Suspense } from "react";

import { BookingStatusPage } from "@/components/booking-status";

export const metadata: Metadata = {
  title: "On the way",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

async function Content({ params }: { params: Promise<{ id: string }> }) {
  return <BookingStatusPage id={(await params).id} />;
}

export default function Page({ params }: PageProps<"/booking/[id]">) {
  return (
    <Suspense>
      <Content params={params} />
    </Suspense>
  );
}
