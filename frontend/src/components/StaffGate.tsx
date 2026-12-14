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
            if (active) setState({ kind: "denied", message: "Sign in to access the staff area." });
            return;
        } 
        try {
            const user = await apiRequest<StaffUser>("/users/me", { token });
            if (!active) return;
            
        }
    )
    }

)


}