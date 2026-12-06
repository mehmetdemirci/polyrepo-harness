import type { InputHTMLAttributes } from "react";
import styles from "./TextField.module.scss";

/** An input, with a label above it when one is given. */
export function TextField({ label, ...props }: InputHTMLAttributes<HTMLInputElement> & { label?: string }) {
  const input = <input {...props} className={styles.input} />;
  if (!label) return input;
  return (
    <label className={styles.field}>
      {label}
      {input}
    </label>
  );
}
