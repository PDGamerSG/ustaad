"use client";

import { create } from "zustand";

import { CodeDialog } from "@/components/code-dialog";
import { useSession } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { post, type Session } from "@/lib/api";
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
  const { mutate } = useSession();
  return (
    <CodeDialog
      open={finish !== null}
      title={workshopName}
      help={t("signInHelp")}
      onCode={async (code) => {
        const session = await post<Session>("/session", { workshop_id: workshopId, code });
        await mutate(session, { revalidate: false });
      }}
      onClose={(signedIn) => {
        finish?.(signedIn);
        useWaiting.setState({ finish: null });
      }}
    />
  );
}
