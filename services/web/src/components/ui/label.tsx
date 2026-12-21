import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/** The caller gives `htmlFor`, or puts the control inside. */
export function Label({ className, ...props }: ComponentProps<"label">) {
  const classes = cn("block text-sm font-semibold", className);
  // biome-ignore lint/a11y/noLabelWithoutControl: the caller gives htmlFor or wraps the control
  return <label data-slot="label" className={classes} {...props} />;
}
