"use client";

import { useState } from "react";
import { toast } from "sonner";

import { MessageFields, readyMessage, type Texts } from "@/components/console/message-fields";
import type { NoticeTarget } from "@/components/console/notice-dialog";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { ApiError, post, type Severity } from "@/lib/api";

const EXAMPLES = {
  en: "Example: Fit the stronger hose clamp.",
  hi: "उदाहरण: मज़बूत होज़ क्लैम्प लगाइए।",
  ta: "உதாரணம்: வலுவான ஹோஸ் கிளாம்பைப் பொருத்துங்கள்.",
};
const LEVELS: { value: Severity; label: string }[] = [
  { value: "stop", label: "Do not drive" },
  { value: "soon", label: "Repair within days" },
  { value: "plan", label: "At the next service" },
];
const MONTH = /^20\d\d-(0[1-9]|1[0-2])$/;

type Props = { target: NoticeTarget | null; onClose: () => void; onSent: () => void };

export function RecallDialog({ target, onClose, onSent }: Props) {
  return (
    <Dialog open={target !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[92svh] gap-5 overflow-y-auto p-6 sm:max-w-xl">
        {target && <RecallForm target={target} onClose={onClose} onSent={onSent} />}
      </DialogContent>
    </Dialog>
  );
}

function RecallForm({ target, onClose, onSent }: Props & { target: NoticeTarget }) {
  const [texts, setTexts] = useState<Texts>({});
  const [severity, setSeverity] = useState<Severity | null>(null);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [busy, setBusy] = useState(false);
  const message = readyMessage(texts);
  const wrongMonth = [from, to].some((m) => m && !MONTH.test(m));
  const wrongOrder = !wrongMonth && Boolean(from && to && from > to);

  async function send() {
    setBusy(true);
    try {
      await post("/brand/recalls", {
        variant_id: target.variantId,
        fault_id: target.faultId,
        severity,
        message,
        built_from: from || null,
        built_to: to || null,
      });
      toast.success("Recall started");
      onSent();
      onClose();
    } catch (error) {
      toast.error(
        error instanceof ApiError
          ? `Not started: ${error.message}.`
          : "Not started. Check the network.",
      );
      setBusy(false);
    }
  }

  return (
    <>
      <DialogHeader>
        <DialogTitle className="text-2xl font-bold">Recall</DialogTitle>
        <DialogDescription className="text-base">
          {target.fault} on the {target.car}. Drivers, fleets, owners and workshops with this model
          see it at once.
        </DialogDescription>
      </DialogHeader>
      <form
        className="grid gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        <SelectField
          label="How soon"
          value={severity}
          placeholder="Choose"
          options={LEVELS}
          onChange={(v) => setSeverity(v as Severity)}
        />
        <div className="grid grid-cols-2 gap-3">
          {(
            [
              ["recall-from", "Built from (optional)", from, setFrom],
              ["recall-to", "Built until (optional)", to, setTo],
            ] as const
          ).map(([id, label, value, change]) => (
            <div key={id} className="grid gap-1">
              <label htmlFor={id} className="text-sm text-muted-foreground">
                {label}
              </label>
              <Input
                id={id}
                type="month"
                placeholder="2026-03"
                value={value}
                onChange={(e) => change(e.target.value)}
                aria-invalid={wrongOrder || (value !== "" && !MONTH.test(value))}
                className="h-11 bg-card text-base md:text-base"
              />
            </div>
          ))}
        </div>
        <p aria-live="polite" className="text-sm text-muted-foreground">
          {wrongMonth
            ? "Write a month as 2026-03."
            : wrongOrder
              ? "The first month is after the last month."
              : "Without months the recall is for every car of this model."}
        </p>
        <MessageFields id="recall" texts={texts} examples={EXAMPLES} onChange={setTexts} />
        <Button
          type="submit"
          disabled={!message || !severity || wrongMonth || wrongOrder || busy}
          className="h-12 text-base font-semibold"
        >
          Start recall
        </Button>
      </form>
    </>
  );
}
