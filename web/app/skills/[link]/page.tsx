import type { Metadata } from "next";
import { Suspense } from "react";

import { SkillRecord } from "@/components/skill-record";

export const metadata: Metadata = {
  title: "Skill record",
  // The link is the key, so it must not reach search engines or other sites.
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

async function Content({ params }: { params: Promise<{ link: string }> }) {
  return <SkillRecord link={(await params).link} />;
}

export default function Page({ params }: PageProps<"/skills/[link]">) {
  return (
    <Suspense>
      <Content params={params} />
    </Suspense>
  );
}
