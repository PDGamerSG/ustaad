import { Textarea } from "@/components/ui/textarea";

const LANGUAGES = [
  { id: "en", label: "English" },
  { id: "hi", label: "Hindi (optional)" },
  { id: "ta", label: "Tamil (optional)" },
] as const;
const MIN = 5;
const MAX = 300;

export type Texts = Partial<Record<(typeof LANGUAGES)[number]["id"], string>>;

/** The languages that are filled in, or null if the message cannot be sent yet. */
export function readyMessage(texts: Texts): Record<string, string> | null {
  const filled = Object.entries(texts)
    .map(([lang, text]) => [lang, text.trim()])
    .filter(([, text]) => text);
  const ready = texts.en?.trim() && filled.every(([, text]) => text.length >= MIN);
  return ready ? Object.fromEntries(filled) : null;
}

type Props = {
  id: string;
  texts: Texts;
  examples: Required<Texts>;
  onChange: (texts: Texts) => void;
};

export function MessageFields({ id, texts, examples, onChange }: Props) {
  return LANGUAGES.map((l) => (
    <div key={l.id} className="grid gap-1">
      <label htmlFor={`${id}-${l.id}`} className="text-sm text-muted-foreground">
        {l.label}
      </label>
      <Textarea
        id={`${id}-${l.id}`}
        lang={l.id}
        rows={2}
        maxLength={MAX}
        required={l.id === "en"}
        placeholder={examples[l.id]}
        value={texts[l.id] ?? ""}
        onChange={(e) => onChange({ ...texts, [l.id]: e.target.value })}
        className="resize-none bg-card text-base md:text-base"
      />
    </div>
  ));
}
