"use client";

import { SelectField } from "@/components/select-field";
import { useCatalog } from "@/hooks/use-api";
import { useApp } from "@/lib/store";

export function LanguageSelect({ className }: { className?: string }) {
  const lang = useApp((s) => s.lang);
  const set = useApp((s) => s.set);
  const { data } = useCatalog(lang);
  const languages = data?.languages ?? [{ id: "en", name: "English" }];
  return (
    <SelectField
      label="Language"
      value={lang}
      options={languages.map((l) => ({ value: l.id, label: l.name }))}
      onChange={(value) => set({ lang: value })}
      className={className}
    />
  );
}
