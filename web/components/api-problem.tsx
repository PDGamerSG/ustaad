"use client";

import { WifiOff } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useText } from "@/hooks/use-text";

export function ApiProblem({ onRetry }: { onRetry: () => void }) {
  const t = useText();
  return (
    <div role="alert" className="flex flex-col items-start gap-4 py-6">
      <p className="flex items-start gap-3 text-lg">
        <WifiOff className="mt-1 size-5 shrink-0 text-destructive" aria-hidden />
        {t("apiDown")}
      </p>
      <Button size="lg" className="h-11 px-4 text-base" onClick={onRetry}>
        {t("retry")}
      </Button>
    </div>
  );
}
