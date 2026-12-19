import type { Metadata } from "next";
import { Suspense } from "react";

import { Passport } from "@/components/passport";

export const metadata: Metadata = {
  title: "Service passport",
  // The link is the key, so it must not reach search engines or other sites.
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

async function Content({ params }: { params: Promise<{ id: string }> }) {
  return <Passport id={(await params).id} />;
}

export default function Page({ params }: PageProps<"/passport/[id]">) {
  return (
    <Suspense>
      <Content params={params} />
    </Suspense>
  );
}
