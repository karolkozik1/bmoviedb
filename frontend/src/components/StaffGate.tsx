"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { apiRequest, ApiRequestError } from "@/lib/api";

export type StaffUser = { id: number; username: string; role: "user" | "moderator" | "admin" };

type State =
  | { kind: "loading" }
  | { kind: "denied"; message: string }
  | { kind: "allowed"; token: string; user: StaffUser };

export default function StaffGate({ adminOnly = false, children }: {
  adminOnly?: boolean;
  children: (session: { token: string; user: StaffUser }) => ReactNode;
}) {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let active = true;
    void Promise.resolve().then(async () => {
      const token = window.localStorage.getItem("bmoviedb_token");
      if (!token) {
        if (active) setState({ kind: "denied", message: "Sign in to access the staff area." });
        return;
      }
      try {
        const user = await apiRequest<StaffUser>("/users/me", { token });
        if (!active) return;
        if (user.role !== "admin" && (adminOnly || user.role !== "moderator")) {
          setState({ kind: "denied", message: "Your account does not have permission to access this page." });
        } else {
          setState({ kind: "allowed", token, user });
        }
      } catch (error) {
        if (!active) return;
        const message = error instanceof ApiRequestError && error.status === 401
          ? "Your session has expired. Please sign in again."
          : error instanceof Error ? error.message : "Unable to verify your account.";
        setState({ kind: "denied", message });
      }
    });
    return () => { active = false; };
  }, [adminOnly]);

  if (state.kind === "loading") return <main className="staff-page"><p role="status">Checking access…</p></main>;
  if (state.kind === "denied") return (
    <main className="staff-page"><div className="staff-panel"><h1>Access restricted</h1><p role="alert">{state.message}</p><Link href="/profile">Go to profile →</Link></div></main>
  );
  return <>{children({ token: state.token, user: state.user })}</>;
}
