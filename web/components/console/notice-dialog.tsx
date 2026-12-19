"use client";

import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, post } from "@/lib/api";

export type NoticeTarget = { variantId: string; faultId: string; car: string; fault: string };

const LANGUAGES = [
  { id: "en", label: "English", placeholder: "Example: Check the lower clamp first." },
  { id: "hi", label: "Hindi (optional)", placeholder: "उदाहरण: पहले नीचे वाला क्लैम्प देखिए।" },
  { id: "ta", label: "Tamil (optional)", placeholder: "உதாரணம்: முதலில் கீழ் கிளாம்பைப் பாருங்கள்." },
];
const MIN = 5;
const MAX = 300;

type Props = { target: NoticeTarget | null; onClose: () => void; onSent: () => void };

export function NoticeDialog({ target, onClose, onSent }: Props) {
  return (
    <Dialog open={target !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="gap-5 p-6 sm:max-w-xl">
        {target && <NoticeForm target={target} onClose={onClose} onSent={onSent} />}
      </DialogContent>
    </Dialog>
  );
}

function NoticeForm({ target, onClose, onSent }: Props & { target: NoticeTarget }) {
  const [texts, setTexts] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const filled = Object.entries(texts)
    .map(([lang, text]) => [lang, text.trim()])
    .filter(([, text]) => text);
  const ready =
    (texts.en ?? "").trim().length >= MIN && filled.every(([, text]) => text.length >= MIN);

  async function send() {
    setBusy(true);
    try {
      await post("/brand/notices", {
        variant_id: target.variantId,
        fault_id: target.faultId,
        message: Object.fromEntries(filled),
      });
      toast.success("Notice sent");
      onSent();
      onClose();
    } catch (error) {
      toast.error(
        error instanceof ApiError ? `Not sent: ${error.message}.` : "Not sent. Check the network.",
      );
      setBusy(false);
    }
  }

  return (
    <>
      <DialogHeader>
        <DialogTitle className="text-2xl font-bold">Notice to mechanics</DialogTitle>
        <DialogDescription className="text-base">
          Shown when {target.fault.toLowerCase()} is likely on a {target.car}. It does not change
          how Ustaad ranks faults.
        </DialogDescription>
      </DialogHeader>
      <form
        className="grid gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        {LANGUAGES.map((l) => (
          <div key={l.id} className="grid gap-1">
            <label htmlFor={`notice-${l.id}`} className="text-sm text-muted-foreground">
              {l.label}
            </label>
            <Textarea
              id={`notice-${l.id}`}
              lang={l.id}
              rows={2}
              maxLength={MAX}
              required={l.id === "en"}
              placeholder={l.placeholder}
              value={texts[l.id] ?? ""}
              onChange={(e) => setTexts({ ...texts, [l.id]: e.target.value })}
              className="resize-none bg-card text-base md:text-base"
            />
          </div>
        ))}
        <Button type="submit" disabled={!ready || busy} className="h-12 text-base font-semibold">
          Send notice
        </Button>
      </form>
    </>
  );
}
