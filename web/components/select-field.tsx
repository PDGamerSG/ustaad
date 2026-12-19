"use client";

import { useId } from "react";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";

type Props = {
  label: string;
  hideLabel?: boolean;
  value: string | null;
  placeholder?: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
  className?: string;
};

export function SelectField({
  label,
  hideLabel,
  value,
  placeholder,
  options,
  onChange,
  className,
}: Props) {
  const id = useId();
  return (
    <div className={cn("min-w-0", className)}>
      <label
        htmlFor={id}
        className={hideLabel ? "sr-only" : "mb-1 block text-sm text-muted-foreground"}
      >
        {label}
      </label>
      <Select items={options} value={value} onValueChange={(v) => v && onChange(v)}>
        <SelectTrigger
          id={id}
          className="w-full min-w-0 bg-card text-base data-[size=default]:h-11"
        >
          <SelectValue placeholder={placeholder} />
        </SelectTrigger>
        <SelectContent>
          {options.map((o) => (
            <SelectItem key={o.value} value={o.value} className="min-h-10 text-base">
              {o.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}
