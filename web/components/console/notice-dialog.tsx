"use client";

import { useState } from "react";
import { toast } from "sonner";

import { MessageFields, readyMessage, type Texts } from "@/components/console/message-fields";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ApiError, post } from "@/lib/api";

export type NoticeTarget = { variantId: string; faultId: string; car: string; fault: string };

const EXAMPLES = {
  en: "Example: Check the lower clamp first.",
  hi: "उदाहरण: पहले नीचे वाला क्लैम्प देखिए।",
  ta: "உதாரணம்: முதலில் கீழ் கிளாம்பைப் பாருங்கள்.",
};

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
  const [texts, setTexts] = useState<Texts>({});
  const [busy, setBusy] = useState(false);
  const message = readyMessage(texts);

  async function send() {
    setBusy(true);
    try {
      await post("/brand/notices", {
        variant_id: target.variantId,
        fault_id: target.faultId,
        message,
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
        <MessageFields id="notice" texts={texts} examples={EXAMPLES} onChange={setTexts} />
        <Button type="submit" disabled={!message || busy} className="h-12 text-base font-semibold">
          Send notice
        </Button>
      </form>
    </>
  );
}
