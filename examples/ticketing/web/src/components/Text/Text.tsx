import type { HTMLAttributes } from "react";
import styles from "./Text.module.scss";

type Tone = "muted" | "error" | "warning";

/** A paragraph in one of the app's tones: secondary text, an error, or a warning. */
export function Text({ tone, className = "", ...props }: HTMLAttributes<HTMLParagraphElement> & { tone: Tone }) {
  return <p {...props} className={`${styles[tone]} ${className}`} />;
}

export function Muted({ className = "", ...props }: HTMLAttributes<HTMLSpanElement>) {
  return <span {...props} className={`${styles.muted} ${className}`} />;
}
