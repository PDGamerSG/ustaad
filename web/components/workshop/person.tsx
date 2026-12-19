"use client";

import { UserPlus } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import useSWR from "swr";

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
import { useSignIn } from "@/components/workshop/sign-in";
import { useSession } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { get, type Person, post } from "@/lib/api";
import { useApp } from "@/lib/store";

const NOBODY = "nobody";
const MAX_NAME = 40;

/** The people of the chosen workshop. Keeps the last list on the phone for offline jobs. */
function useCrew() {
  const { workshopId, crew } = useApp();
  const { data: session } = useSession();
  const signedIn = session?.workshop_id === workshopId;
  const { data, mutate } = useSWR<Person[]>(
    signedIn ? ["/workshop/mechanics", workshopId] : null,
    ([path]: [string]) => get<Person[]>(path),
    { revalidateOnFocus: false },
  );
  useEffect(() => {
    if (data) useApp.setState((s) => ({ crew: { ...s.crew, [workshopId]: data } }));
  }, [data, workshopId]);
  return { people: data ?? crew[workshopId] ?? [], refresh: mutate };
}

/** Optional: who did this job. It counts for that person's own skill record. */
export function PersonField() {
  const t = useText();
  const { mechanicId, set } = useApp();
  const { people, refresh } = useCrew();
  const ensureSignedIn = useSignIn();
  const [adding, setAdding] = useState(false);
  const chosen = people.find((p) => p.id === mechanicId)?.id ?? NOBODY;

  return (
    <div className="grid grid-cols-[1fr_auto] items-end gap-2 [&_label]:text-white/85">
      <SelectField
        label={t("person")}
        value={chosen}
        options={[
          { value: NOBODY, label: t("personNone") },
          ...people.map((p) => ({ value: p.id, label: p.name })),
        ]}
        onChange={(id) => set({ mechanicId: id === NOBODY ? null : id })}
      />
      <Button
        variant="secondary"
        className="h-11 px-4 text-base"
        onClick={async () => {
          if (await ensureSignedIn()) setAdding(true);
        }}
      >
        <UserPlus aria-hidden />
        {t("personAdd")}
      </Button>
      <AddPerson
        open={adding}
        onClose={() => setAdding(false)}
        onAdded={async (person) => {
          await refresh();
          set({ mechanicId: person.id });
        }}
      />
    </div>
  );
}

type AddProps = {
  open: boolean;
  onClose: () => void;
  onAdded: (person: Person) => Promise<void>;
};

function AddPerson({ open, onClose, onAdded }: AddProps) {
  const t = useText();
  const [name, setName] = useState("");
  const [made, setMade] = useState<(Person & { link: string }) | null>(null);
  const [busy, setBusy] = useState(false);

  function close() {
    setName("");
    setMade(null);
    onClose();
  }

  async function add() {
    setBusy(true);
    try {
      const person = await post<Person & { link: string }>("/workshop/mechanics", { name });
      await onAdded(person);
      setMade(person);
    } catch {
      toast.error(t("apiDown"));
    } finally {
      setBusy(false);
    }
  }

  const record = made && `${location.origin}/skills/${made.link}`;
  return (
    <Dialog open={open} onOpenChange={(next) => !next && close()}>
      <DialogContent className="gap-5 p-6">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold">
            {made ? t("recordMade", { name: made.name }) : t("personAdd")}
          </DialogTitle>
          <DialogDescription className="text-base">
            {t(made ? "recordOnce" : "personHelp")}
          </DialogDescription>
        </DialogHeader>
        {record ? (
          <>
            <a href={record} target="_blank" rel="noreferrer" className="justify-self-center">
              <QRCodeSVG value={record} size={220} title={t("record")} />
            </a>
            <Button className="h-12 text-base font-semibold" onClick={close}>
              {t("recordScanned")}
            </Button>
          </>
        ) : (
          <form
            className="grid gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void add();
            }}
          >
            <label htmlFor="person-name" className="text-sm text-muted-foreground">
              {t("personName")}
            </label>
            <Input
              id="person-name"
              autoFocus
              required
              autoComplete="off"
              maxLength={MAX_NAME}
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="h-12 text-lg md:text-lg"
            />
            <Button
              type="submit"
              disabled={busy || !name.trim()}
              className="h-12 text-base font-semibold"
            >
              {t("add")}
            </Button>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}

/** A person with a record scans into a new workshop: /workshop?join=… */
export function JoinWorkshop({ workshopName }: { workshopName: string }) {
  const t = useText();
  const params = useSearchParams();
  const router = useRouter();
  const ensureSignedIn = useSignIn();
  const { refresh } = useCrew();
  const { set } = useApp();
  const link = params.get("join");

  async function join() {
    if (!(await ensureSignedIn())) return;
    try {
      const person = await post<Person>("/workshop/mechanics", { link });
      await refresh();
      set({ mechanicId: person.id });
      toast.success(t("joined", { name: person.name, workshop: workshopName }));
      router.replace("/workshop");
    } catch {
      toast.error(t("joinFailed"));
    }
  }

  if (!link) return null;
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-3 bg-card px-5 py-4 ring-1 ring-border sm:px-8 lg:mb-5 lg:rounded-xl">
      <p className="text-lg font-semibold">{t("joinAsk", { workshop: workshopName })}</p>
      <Button className="h-11 px-4 text-base" onClick={join}>
        {t("joinYes")}
      </Button>
      <Button
        variant="ghost"
        className="h-11 px-4 text-base"
        onClick={() => router.replace("/workshop")}
      >
        {t("no")}
      </Button>
    </div>
  );
}
