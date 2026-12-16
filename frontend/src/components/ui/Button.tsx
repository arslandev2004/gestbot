import { LoaderCircle } from "lucide-react";
import type { ButtonHTMLAttributes, Ref } from "react";
import { Link, type LinkProps } from "react-router";
import { buttonClass, type Variant } from "./buttonClass";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  loading?: boolean;
  ref?: Ref<HTMLButtonElement>;
}

export function Button({ variant, loading, className, children, disabled, ...rest }: ButtonProps) {
  return (
    <button type="button" className={buttonClass(variant, className)} disabled={disabled || loading}
      aria-busy={loading || undefined} {...rest}>
      {loading && <LoaderCircle className="animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

export function ButtonLink({ variant, className, ...rest }: LinkProps & { variant?: Variant }) {
  return <Link className={buttonClass(variant, className)} {...rest} />;
}
