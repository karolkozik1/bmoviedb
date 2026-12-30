"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import CreditDiff from "@/components/CreditDiff";
import { apiRequest, type MovieCorrection, type Person } from "@/lib/api";
import "../submissions/submissions.css";

export default function MyCorrectionsPage() {
    const [items, setItems] = useState<MovieCorrection[]>([]);
    const [people, setPeople] = useState<Person[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    useEffect(() => {
        let active = true;
        void Promise.resolve().then(async () => {
            const token = localStorage.getItem("bmoviedb_token");
            if (!token) { if (active) { setError("Sign in to view your corrections."); setLoading(false); } return; }
            try {
                const [list, knownPeople] = await Promise.all([
                    apiRequest<MovieCorrection[]>("/users/me/corrections", { token }),
                    apiRequest<Person[]>("/people"),
                ]);
                if (active) { setItems(list); setPeople(knownPeople); }
            } catch (reason) { if (active) setError(reason instanceof Error ? reason.message : "Request failed"); }
            finally { if (active) setLoading(false); }
        });
        return () => { active = false; };
    }, []);
    return <main className="submission-page"><Link href="/profile">← Back to profile</Link>
    <div className="account-heading"><span className="section-kicker">YOUR CONTRIBUTIONS</span><h1>My corrections</h1></div>
    {loading && <p role="status">Loading…</p>}{error && <p role="alert">{error}</p>}
    {!loading && !error && (items.length ? <div className="submission-list">{items.map(item =>
      <article className="submission-item" key={item.id}>
        <div className="submission-item-head"><h2>{item.movie_title ?? `Movie #${item.movie_id}`}</h2><span className={`submission-status submission-${item.status}`}>{item.status}</span></div>
        <small>Submitted {new Date(item.created_at).toLocaleDateString()}</small>
        <ul>{Object.entries(item.proposed_changes).map(([field, value]) => <li key={field}><strong>{field}:</strong> {field === "people_roles" && Array.isArray(value) && Array.isArray(item.original_values[field]) ?
          <CreditDiff before={item.original_values[field] as {person_id:number;role:string}[]}
            after={value as {person_id:number;role:string}[]} people={people}/>
          : JSON.stringify(value)}</li>)}</ul>
        {item.rejection_reason && <p><strong>Rejection reason:</strong> {item.rejection_reason}</p>}
        <p><Link href={`/movies/${item.movie_id}`}>View film</Link></p>
      </article>)}</div> : <p>No correction proposals yet.</p>)}
  </main>;
}
