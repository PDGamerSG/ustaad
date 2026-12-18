import type { Metadata } from "next";

import { Console } from "@/components/console/console";

export const metadata: Metadata = { title: "Console" };

export default function Page() {
  return <Console />;
}
