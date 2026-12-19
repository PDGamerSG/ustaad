"use client";

import { Plus } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";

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
import { useCatalog } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { ApiError, post } from "@/lib/api";
import type { Key } from "@/lib/i18n";
import { fleetCarLink } from "@/lib/job-link";
import { useApp } from "@/lib/store";

const MAX_LABEL = 30;
const refusals: Record<number, Key> = { 409: "fleetNameTaken", 429: "fleetFull" };

type Made = { id: string; label: string; key: string };

export function AddCar({ path, onAdded }: { path: string; onAdded: () => Promise<void> }) {
  const t = useText();
  const lang = useApp((s) => s.lang);
  const { data: catalog } = useCatalog(lang);
  const [open, setOpen] = useState(false);
  const [label, setLabel] = useState("");
  const [variant, setVariant] = useState<string | null>(null);
  const [made, setMade] = useState<Made | null>(null);
  const [problem, setProblem] = useState<Key | null>(null);
  const [busy, setBusy] = useState(false);

  function close() {
    setOpen(false);
    setLabel("");
    setMade(null);
    setProblem(null);
  }

  async function add() {
    setBusy(true);
    setProblem(null);
    try {
      setMade(await post<Made>(`${path}/cars`, { label, variant_id: variant }));
      await onAdded();
    } catch (error) {
      setProblem((error instanceof ApiError && refusals[error.status]) || "apiDown");
    } finally {
      setBusy(false);
    }
  }

  const link = made && fleetCarLink(made.key);
  return (
    <>
      <Button className="mt-4 h-12 px-5 text-base font-semibold" onClick={() => setOpen(true)}>
        <Plus aria-hidden />
        {t("fleetAdd")}
      </Button>
      <Dialog open={open} onOpenChange={(next) => !next && close()}>
        <DialogContent className="gap-5 p-6">
          <DialogHeader>
            <DialogTitle className="text-2xl font-bold">{made?.label ?? t("fleetAdd")}</DialogTitle>
            <DialogDescription className="text-base">
              {t(made ? "fleetScan" : "fleetLabelHelp")}
            </DialogDescription>
          </DialogHeader>
          {link ? (
            <>
              <QRCodeSVG
                value={link}
                size={220}
                title={t("fleetScan")}
                className="justify-self-center"
              />
              <a
                href={link}
                target="_blank"
                rel="noreferrer"
                className="justify-self-center font-semibold text-dado underline underline-offset-4"
              >
                {t("fleetOpenHere")}
              </a>
              <Button className="h-12 text-base font-semibold" onClick={close}>
                {t("recordScanned")}
              </Button>
            </>
          ) : (
            <form
              className="grid gap-4"
              onSubmit={(e) => {
                e.preventDefault();
                void add();
              }}
            >
              <div>
                <label htmlFor="car-label" className="mb-1 block text-sm text-muted-foreground">
                  {t("fleetLabel")}
                </label>
                <Input
                  id="car-label"
                  autoFocus
                  required
                  autoComplete="off"
                  maxLength={MAX_LABEL}
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  className="h-12 text-lg md:text-lg"
                />
              </div>
              <SelectField
                label={t("car")}
                value={variant}
                placeholder={t("fleetModel")}
                options={(catalog?.variants ?? []).map((v) => ({ value: v.id, label: v.name }))}
                onChange={setVariant}
              />
              {problem && (
                <p role="alert" className="font-semibold text-destructive">
                  {t(problem)}
                </p>
              )}
              <Button
                type="submit"
                disabled={busy || !label.trim() || !variant}
                className="h-12 text-base font-semibold"
              >
                {t("add")}
              </Button>
            </form>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
