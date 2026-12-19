"use client";

import { Trash2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useText } from "@/hooks/use-text";
import { cn } from "@/lib/utils";

type Props = {
  label: string;
  help: string;
  onConfirm: () => Promise<void>;
  /** For a button that repeats in a list. */
  quiet?: boolean;
  className?: string;
};

/** A button for something that cannot be undone. It asks once more. */
export function Confirm({ label, help, onConfirm, quiet, className }: Props) {
  const t = useText();
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<"idle" | "busy" | "failed">("idle");

  async function confirm() {
    setState("busy");
    try {
      await onConfirm();
      setOpen(false);
      setState("idle");
    } catch {
      setState("failed");
    }
  }

  return (
    <div className={className}>
      <Button
        variant={quiet ? "ghost" : "destructive"}
        className={cn("h-11 px-3 text-base", quiet && "text-muted-foreground")}
        onClick={() => {
          setState("idle");
          setOpen(true);
        }}
      >
        <Trash2 aria-hidden />
        {label}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="gap-5 p-6">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold">{label}</DialogTitle>
            <DialogDescription className="text-base">{help}</DialogDescription>
          </DialogHeader>
          {state === "failed" && (
            <p role="alert" className="font-semibold text-destructive">
              {t("apiDown")}
            </p>
          )}
          <div className="grid gap-2 sm:grid-cols-2">
            <Button variant="outline" className="h-12 text-base" onClick={() => setOpen(false)}>
              {t("recordKeep")}
            </Button>
            <Button
              className="h-12 bg-destructive text-base text-white hover:bg-destructive/90"
              disabled={state === "busy"}
              onClick={confirm}
            >
              {label}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
