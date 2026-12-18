"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const pages = [
  { href: "/workshop", label: "Workshop" },
  { href: "/car", label: "In the car" },
  { href: "/owner", label: "Owners" },
  { href: "/console", label: "Console" },
];

export function SiteHeader() {
  const path = usePathname();
  // The in-car screen fills the display and has its own top bar.
  if (path === "/car") return null;
  return (
    <header className="bg-dado-deep text-white print:hidden">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-2 px-4 sm:px-6">
        <Link href="/" className="type-wide text-lg sm:text-xl outline-offset-4">
          Ustaad
        </Link>
        <nav className="flex text-sm sm:text-base">
          {pages.map((p) => (
            <Link
              key={p.href}
              href={p.href}
              aria-current={path === p.href ? "page" : undefined}
              className={cn(
                "rounded-md px-2 py-2 text-white/80 hover:text-white focus-visible:outline-2 focus-visible:outline-marigold sm:px-3",
                path === p.href && "font-semibold text-white underline decoration-marigold decoration-3 underline-offset-8",
              )}
            >
              {p.label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
