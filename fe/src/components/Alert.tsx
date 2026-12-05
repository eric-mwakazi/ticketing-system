import type { ReactNode } from "react";

interface AlertProps {
  kind: "error" | "success";
  children: ReactNode;
}

/** Errors interrupt screen readers (alert); good news waits its turn (status). */
export function Alert({ kind, children }: AlertProps) {
  return (
    <div
      className={`alert alert--${kind}`}
      role={kind === "error" ? "alert" : "status"}
    >
      {children}
    </div>
  );
}
