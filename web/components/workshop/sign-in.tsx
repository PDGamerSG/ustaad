"use client";

import { useState } from "react";
import { create } from "zustand";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useHealth, useSession } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { ApiError, post, type Session } from "@/lib/api";
import { useApp } from "@/lib/store";

type Waiting = { finish: ((signedIn: boolean) => void) | null };
const useWaiting = create<Waiting>(() => ({ finish: null }));

/** Resolves to true once the chosen workshop is signed in, or false if the person cancels. */
export function useSignIn() {
  const { data: session } = useSession();
  const workshopId = useApp((s) => s.workshopId);
  return async function ensure(again = false): Promise<boolean> {
    if (!again && session?.workshop_id === workshopId) return true;
    return new Promise((finish) => useWaiting.setState({ finish }));
  };
}

export function SignInDialog({ workshopName }: { workshopName: string }) {
  const t = useText();
  const finish = useWaiting((s) => s.finish);
  const workshopId = useApp((s) => s.workshopId);
  const { data: health } = useHealth();
  const { mutate } = useSession();
  const [code, setCode] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  function close(signedIn: boolean) {
    finish?.(signedIn);
    useWaiting.setState({ finish: null });
    setCode("");
    setProblem("");
  }

  async function submit() {
    setBusy(true);
    try {
      await mutate(await post<Session>("/session", { workshop_id: workshopId, code }), {
        revalidate: false,
      });
      close(true);
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      setProblem(t(status === 401 ? "codeWrong" : status === 429 ? "codeWait" : "apiDown"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={finish !== null} onOpenChange={(open) => !open && close(false)}>
      <DialogContent className="gap-5 p-6">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold">{workshopName}</DialogTitle>
          <DialogDescription className="text-base">{t("signInHelp")}</DialogDescription>
        </DialogHeader>
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <label htmlFor="workshop-code" className="text-sm text-muted-foreground">
            {t("code")}
          </label>
          <Input
            id="workshop-code"
            type="password"
            autoComplete="current-password"
            autoFocus
            required
            maxLength={64}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            aria-invalid={problem !== ""}
            aria-describedby="workshop-code-note"
            className="h-14 text-2xl md:text-2xl"
          />
          <p id="workshop-code-note" aria-live="polite" className="min-h-6">
            {problem ? (
              <span className="font-semibold text-destructive">{problem}</span>
            ) : (
              health?.demo_sign_in && t("codeDemo")
            )}
          </p>
          <Button type="submit" disabled={busy || !code} className="h-14 text-lg font-semibold">
            {t("signIn")}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
