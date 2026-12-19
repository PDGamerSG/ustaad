"use client";

import { Megaphone } from "lucide-react";

import { useText } from "@/hooks/use-text";
import type { Notice } from "@/lib/api";
import { useApp } from "@/lib/store";

/** What the manufacturer wants mechanics to know about a fault that is likely now. */
export function Notices({ notices }: { notices: Notice[] }) {
  const t = useText();
  const lang = useApp((s) => s.lang);
  return notices.map((n) => (
    <aside
      key={n.id}
      className="mx-5 mt-5 flex gap-4 rounded-lg border-2 border-dado bg-card p-4 sm:mx-8"
    >
      <Megaphone className="mt-0.5 size-6 shrink-0 text-dado" aria-hidden />
      <div>
        <p className="text-sm text-muted-foreground">
          {t("noticeFrom")},{" "}
          <time dateTime={n.created_at}>
            {new Date(n.created_at).toLocaleDateString(`${lang === "od" ? "or" : lang}-IN`, {
              day: "numeric",
              month: "long",
            })}
          </time>
        </p>
        <p className="mt-0.5 text-lg font-semibold">{n.message}</p>
      </div>
    </aside>
  ));
}
