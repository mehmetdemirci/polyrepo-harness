import type { FormHTMLAttributes } from "react";
import styles from "./Form.module.scss";

export function Form({ inline = false, className = "", ...props }: FormHTMLAttributes<HTMLFormElement> & { inline?: boolean }) {
  return <form {...props} className={`${styles.form} ${inline ? styles.inline : ""} ${className}`} />;
}
