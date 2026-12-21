import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export const fieldClasses =
  "w-full min-w-0 rounded-lg border border-input bg-card px-3 py-2 text-[15px] shadow-xs transition-[border-color,box-shadow] placeholder:text-muted-foreground hover:border-foreground/30 focus-visible:border-lime-strong focus-visible:shadow-[0_0_0_4px_rgb(218_250_156/0.6)] focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-50 aria-invalid:border-2 aria-invalid:border-destructive";

export function Input({ className, type, ...props }: ComponentProps<"input">) {
  const file =
    type === "file" &&
    "cursor-pointer py-1.5 file:mr-3 file:cursor-pointer file:rounded file:border-0 file:bg-secondary file:px-3 file:py-1 file:text-sm file:font-semibold file:text-secondary-foreground";
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(fieldClasses, "h-10", file, className)}
      {...props}
    />
  );
}
