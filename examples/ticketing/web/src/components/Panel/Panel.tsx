import type { HTMLAttributes } from "react";
import styles from "./Panel.module.scss";

export function Panel({ className = "", ...props }: HTMLAttributes<HTMLElement>) {
  return <section {...props} className={`${styles.panel} ${className}`} />;
}
