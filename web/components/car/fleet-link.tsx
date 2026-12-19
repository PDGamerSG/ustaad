"use client";

import { Building2 } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useText } from "@/hooks/use-text";
import { get } from "@/lib/api";
import { fleetKeyFrom } from "@/lib/job-link";
import { useApp } from "@/lib/store";

type Invitation = { key: string; fleet: string; label: string; variant_id: string };

/** Asks in the car before it reports to a fleet. Opened by /car#fleet=… */
export function JoinFleet() {
  const t = useText();
  const { set } = useApp();
  const [invited, setInvited] = useState<Invitation | null>(null);

  useEffect(() => {
    const key = fleetKeyFrom(location.hash);
    if (!key) return;
    // The key is a secret, so it does not stay in the address bar.
    history.replaceState(null, "", location.pathname);
    get<Omit<Invitation, "key">>(`/fleet-cars/${encodeURIComponent(key)}`).then(
      (car) => setInvited({ ...car, key }),
      () => toast.error(t("fleetCarFailed")),
    );
  }, [t]);

  if (!invited) return null;
  const names = { fleet: invited.fleet, name: invited.label };
  return (
    <Dialog open onOpenChange={(next) => !next && setInvited(null)}>
      <DialogContent className="gap-5 p-6">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold">{t("fleetCarAsk", names)}</DialogTitle>
          <DialogDescription className="text-base">{t("fleetCarHelp", names)}</DialogDescription>
        </DialogHeader>
        <div className="grid gap-2 sm:grid-cols-2">
          <Button
            className="h-14 text-lg font-semibold"
            onClick={() => {
              const { key, fleet, label, variant_id } = invited;
              set({ fleetCar: { key, fleet, label, variantId: variant_id }, variantId: variant_id });
              setInvited(null);
            }}
          >
            {t("fleetCarYes")}
          </Button>
          <Button variant="outline" className="h-14 text-lg" onClick={() => setInvited(null)}>
            {t("no")}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

/** Always tells the driver who gets the state of this car, and lets them end it. */
export function FleetLine({ carId }: { carId: string }) {
  const t = useText();
  const { fleetCar, set } = useApp();
  if (!fleetCar) return null;
  const names = { fleet: fleetCar.fleet, name: fleetCar.label };
  const sends = fleetCar.variantId === carId;
  return (
    <section className="rounded-2xl bg-dado p-5">
      <p className="flex items-start gap-3 text-lg">
        <Building2 className="mt-1 size-5 shrink-0" aria-hidden />
        {t(sends ? "fleetCarHelp" : "fleetCarOther", names)}
      </p>
      <button
        type="button"
        onClick={() => set({ fleetCar: null })}
        className="mt-2 min-h-11 rounded-md font-semibold underline underline-offset-4 outline-none focus-visible:outline-2 focus-visible:outline-marigold"
      >
        {t("fleetCarLeave")}
      </button>
    </section>
  );
}
