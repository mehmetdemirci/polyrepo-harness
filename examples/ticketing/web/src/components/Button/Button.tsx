import type { AnchorHTMLAttributes, ButtonHTMLAttributes } from "react";
import styles from "./Button.module.scss";

export function Button({ className = "", ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button {...props} className={`${styles.button} ${className}`} />;
}

/** A link that looks like a button: navigation, not an action. */
export function ButtonLink({ className = "", ...props }: AnchorHTMLAttributes<HTMLAnchorElement>) {
  return <a {...props} className={`${styles.button} ${className}`} />;
}
