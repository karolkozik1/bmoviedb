"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import "./submissions.css";

type Submission = {
     id: number;
     title: string;
     original_title: string | null;
     release_year: number | null;
     status: "pending" | "approved" | "rejected";
     rejection_reason: string | null;
     created_at: string;
};

const STATUS: Record<Submission["status"], string> = {
    pending: "Awaiting moderation",
    approved: "Approved",
    rejected: "Rejected",
};

export default function SubmissionsPage() {
    const [items, setItems] = useState<Submission[]>([]);
    const [loading, setLoading] = useState(true);
    const [signedOut, setSignedOut] = useState(false);
    const [error, setError] = useState("");
    useEffect(() => {
        let active = true;
        const token = localStorage.getItem("bmoviedb_token");
        void Promise.resolve().then(async () => {
            if (!token) {
                if (active) { setSignedOut(true); setLoading(false); }
                return;
            }
            try {
                const submissions = await apiRequest<Submission[]>("/users/me/submissions", { token });
                if (active) setItems(submissions);
            } catch (reason) {
                if (active) setError(reason instanceof Error ? reason.message : "Could not load submissions.");
            } finally { if (active) setLoading(false); }
        });
        return () => { active = false; };
    }, []);
    return <main className="submission-page">
    <Link href="/profile" className="submission-back">← Back to profile</Link>
    <div className="account-heading">
      <span className="section-kicker">YOUR CONTRIBUTIONS</span>
      <h1>My movie submissions<span className="heading-period">.</span></h1>
      <p>Track the films you have submitted for review and see moderator decisions.</p>
    </div>
    <div className="submission-controls"><Link href="/movies/new">+ Submit another movie</Link> · <Link href="/profile/corrections">My correction proposals →</Link></div>
    {loading && <p role="status">Loading submissions…</p>}
    {signedOut && <p>Please <Link href="/profile">sign in</Link> to view your submissions.</p>}
    {error && <p className="submission-error" role="alert">{error}</p>}
    {!loading && !signedOut && !error && (items.length ? <div className="submission-list">{items.map(item =>
      <article className="submission-item" key={item.id}>
        <div className="submission-item-head"><h2>{item.title}{item.release_year ? ` (${item.release_year})` : ""}</h2><span className={`submission-status submission-${item.status}`}>{STATUS[item.status] ?? item.status}</span></div>
        {item.original_title && <p>Original title: {item.original_title}</p>}
        <small>Submitted {new Date(item.created_at).toLocaleDateString("en-US")} · Film #{item.id}</small>
        {item.status === "rejected" && <p className="submission-reason"><strong>Reason for rejection:</strong> {item.rejection_reason || "No reason provided."}</p>}
        {item.status === "approved" && <Link href={`/movies/${item.id}`}>View published film →</Link>}
      </article>
    )}</div> : <p>No submissions yet. Your films will appear here after you submit them.</p>)}
  </main>;
}
