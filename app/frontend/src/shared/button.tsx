import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { twMerge } from "tailwind-merge";

const buttonVariants = cva("button", {
  variants: { variant: { primary: "button-primary", outline: "button-outline" } },
  defaultVariants: { variant: "primary" },
});

export function Button({ className, variant, ...props }: ComponentProps<"button"> & VariantProps<typeof buttonVariants>) {
  return <button data-slot="button" className={twMerge(buttonVariants({ variant }), className)} {...props} />;
}
