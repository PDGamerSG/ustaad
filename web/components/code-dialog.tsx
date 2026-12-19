"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useHealth } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { ApiError } from "@/lib/api";

type Props = {
  open: boolean;
  title: string;
  help: string;
  /** Signs in with the code. Throws if the API refuses it. */
  onCode: (code: string) => Promise<void>;
  onClose: (signedIn: boolean) => void;
};

/** Asks for a sign-in code, for a workshop or for the manufacturer. */
export function CodeDialog({ open, title, help, onCode, onClose }: Props) {
  const t = useText();
  const { data: health } = useHealth();
  const [code, setCode] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  function close(signedIn: boolean) {
    onClose(signedIn);
    setCode("");
    setProblem("");
  }

  async function submit() {
    setBusy(true);
    try {
      await onCode(code);
      close(true);
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      setProblem(t(status === 401 ? "codeWrong" : status === 429 ? "codeWait" : "apiDown"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={(next) => !next && close(false)}>
      <DialogContent className="gap-5 p-6">
        <DialogHeader>
          <DialogTitle className="text-2xl font-bold">{title}</DialogTitle>
          <DialogDescription className="text-base">{help}</DialogDescription>
        </DialogHeader>
        <form
          className="grid gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            void submit();
          }}
        >
          <label htmlFor="sign-in-code" className="text-sm text-muted-foreground">
            {t("code")}
          </label>
          <Input
            id="sign-in-code"
            type="password"
            autoComplete="current-password"
            autoFocus
            required
            maxLength={64}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            aria-invalid={problem !== ""}
            aria-describedby="sign-in-note"
            className="h-14 text-2xl md:text-2xl"
          />
          <p id="sign-in-note" aria-live="polite" className="min-h-6">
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
