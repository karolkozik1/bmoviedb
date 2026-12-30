"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import StaffGate from "@/components/StaffGate";
import CreditDiff from "@/components/CreditDiff";
import { apiRequest, ApiRequestError, type MovieCorrection, type Person } from "@/lib/api";
import "./staff.css";

type PendingMovie = {
    id: number;
    title: string;
    original_title: string | null;
    release_year: number | null;
    description: string | null;
    created_by_user_id: number | null;
    created_by_username: string | null;
    created_at: string;
};
type PendingReview = {
    id: number;
    movie_id: number;
    user_id: number;
    author_username: string;
    content: string | null;
    rating: number;
    created_at: string;
};
type Tab = "movies" | "reviews" | "corrections";

function errorText(error: unknown) {
    if (error instanceof ApiRequestError) {
        if (error.status === 409) return "This item has already been processed. Refresh the queue.";
        if (error.status === 403) return "You no longer have permissions for this action.";
        if (error.status === 401) return "Your session has expired. Sign in again.";
    }
    return error instanceof Error ? error.message : "An unexpected error occurred.";
}

function ModerationDashboard({ token }: { token: string }) {
    const [tab, setTab] = useState<Tab>("movies");
    const [movies, setMovies] = useState<PendingMovie[]>([]);
    const [reviews, setReviews] = useState<PendingReview[]>([]);
    const [corrections, setCorrections] = useState<MovieCorrection[]>([]);
    const [people, setPeople] = useState<Person[]>([]);
    const [refreshKey, setRefreshKey] = useState(0);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState<string | null>(null);
    const [reasons, setReasons] = useState<Record<string, string>>({});
    const [error, setError] = useState("");
    const [message, setMessage] = useState("");

    useEffect(() => {
        let isCurrentRequest = true;
        Promise.all([
            apiRequest<PendingMovie[]>("/moderation/movies/pending", { token }),
            apiRequest<PendingReview[]>("/moderation/reviews/pending", { token }),
            apiRequest<MovieCorrection[]>("/moderation/corrections/pending", { token }),
            apiRequest<Person[]>("/people"),
        ])
            .then(([movieItems, reviewItems, correctionItems, peopleItems]) => {
                if (!isCurrentRequest) return;
                setMovies(movieItems);
                setReviews(reviewItems);
                setCorrections(correctionItems);
                setPeople(peopleItems);
                setError("");
            })
            .catch((err: unknown) => {
                if (isCurrentRequest) setError(errorText(err));
            })
            .finally(() => {
                if (isCurrentRequest) setLoading(false);
            });

        return () => {
            isCurrentRequest = false;
        };
    }, [refreshKey, token]);

    async function decide(kind: Tab, id: number, decision: "approve" | "reject") {
        const key = `${kind}-${id}`;
        const reason = (reasons[key] ?? "").trim();
        if (decision === "reject" && (reason.length < 10 || reason.length > 1000)) {
            setError("A rejection reason must contain between 10 and 1000 characters.");
            return;
        }
        if (!window.confirm(`${decision === "approve" ? "Approve" : "Reject"} this ${kind === "movies" ? "movie" : "review"}?`)) return;
        setBusy(key);
        setError("");
        setMessage("");
        try {
            const base = kind === "movies" ? "movies" : "reviews";
            await apiRequest(`/moderation/${base}/${id}/${decision}`, {
                method: "POST",
                token,
                ...(decision === "reject" ? { body: JSON.stringify({ reason }) } : {}),
            });
            if (kind === "movies") setMovies((prev) => prev.filter((item) => item.id !== id));
            else setReviews((prev) => prev.filter((item) => item.id !== id));
            setMessage(`${kind === "movies" ? "Movie" : "Review"} ${decision === "approve" ? "approved" : "rejected"}.`);
        } catch (err) {
            setError(errorText(err));
            if (err instanceof ApiRequestError && err.status === 409) {
                setLoading(true);
                setRefreshKey((current) => current + 1);
            }
        } finally {
            setBusy(null);
        }
    }

    async function decideCorrection(id: number, decision: "approve" | "reject") {
        const key = `corrections-${id}`;
        const reason = (reasons[key] ?? "").trim();
        if (decision === "reject" && (reason.length < 10 || reason.length > 1000)) {
            setError("A rejection reason must contain 10-1000 characters."); return;
        }
        if (!window.confirm(`${decision} this correction proposal?`)) return;
        setBusy(key); setError(""); setMessage("");
        try {
            await apiRequest(`/moderation/corrections/${id}/${decision}`, {
                method: "POST", token,
                ...(decision === "reject" ? { body: JSON.stringify({ reason }) } : {}),
            });
            setCorrections(previous => previous.filter(c => c.id !== id));
            setMessage(`Correction ${decision === "approve" ? "approved" : "rejected"}.`);
        } catch (reason) { setError(errorText(reason)); }
        finally { setBusy(null); }
    }

    return (
        <main className="staff-page">
            <div className="staff-heading">
                <span className="section-kicker">BMOVIEDB • STAFF</span>
                <h1>Moderation queue</h1>
                <p>Review community contributions before they appear publicly.</p>
            </div>
            <nav className="staff-links" aria-label="Staff navigation">
                <Link href="/profile">Profile</Link>
                <Link href="/admin">Administration</Link>
            </nav>
            <section className="staff-panel">
                <div className="staff-toolbar">
                    <div className="staff-tabs" role="group" aria-label="Queue type">
                        <button type="button" className={tab === "movies" ? "selected" : ""} onClick={() => setTab("movies")}>Movies ({movies.length})</button>
                        <button type="button" className={tab === "reviews" ? "selected" : ""} onClick={() => setTab("reviews")}>Reviews ({reviews.length})</button>
                        <button type="button" className={tab === "corrections" ? "selected" : ""} onClick={() => setTab("corrections")}>Corrections ({corrections.length})</button>
                    </div>
                    <button
                        type="button"
                        disabled={busy !== null || loading}
                        onClick={() => {
                            setLoading(true);
                            setRefreshKey((current) => current + 1);
                        }}
                    >
                        Refresh
                    </button>
                </div>
                {error && <p className="staff-error" role="alert">{error}</p>}
                {message && <p className="staff-success" role="status">{message}</p>}
                {loading ? <p role="status">Loading pending submissions…</p> : (
                    tab === "movies" ? (
                        movies.length === 0 ? <p className="staff-empty">No movies awaiting moderation.</p> : (
                            <div className="staff-items">
                                {movies.map((movie) => {
                                    const key = `movies-${movie.id}`;
                                    return (
                                        <article className="staff-item" key={movie.id}>
                                            <div className="staff-item-head">
                                                <h2>{movie.title} {movie.release_year ? `(${movie.release_year})` : ""}</h2>
                                                <span>Film #{movie.id}</span>
                                            </div>
                                            {movie.original_title && <p>Original title: {movie.original_title}</p>}
                                            <p><Link href={`/movies/${movie.id}/edit`}>Edit movie and credits →</Link></p>
                                            <p>{movie.description || "No description provided."}</p>
                                            <small>Submitted by user #{movie.created_by_user_id ?? "unknown"}{movie.created_by_username ? ` (${movie.created_by_username})` : ""} · {new Date(movie.created_at).toLocaleDateString()}</small>
                                            <label htmlFor={`reason-${key}`}>Reason for rejection</label>
                                            <textarea
                                                id={`reason-${key}`}
                                                rows={2}
                                                maxLength={1000}
                                                value={reasons[key] ?? ""}
                                                onChange={(event) => setReasons((prev) => ({ ...prev, [key]: event.target.value }))}
                                                placeholder="Required only when rejecting (10–1000 characters)"
                                            />
                                            <div className="staff-item-actions">
                                                <button type="button" disabled={busy !== null} onClick={() => void decide("movies", movie.id, "approve")}>Approve</button>
                                                <button type="button" className="danger" disabled={busy !== null} onClick={() => void decide("movies", movie.id, "reject")}>Reject</button>
                                            </div>
                                        </article>
                                    );
                                })}
                            </div>
                        )
                    ) : tab === "corrections" ? (
                        corrections.length === 0 ? <p className="staff-empty">No pending corrections.</p> :
                        <div className="staff-items">{corrections.map(c => {
                            const key = `corrections-${c.id}`;
                            return <article className="staff-item" key={c.id}>
                                <div className="staff-item-head"><h2>{c.movie_title ?? `Film #${c.movie_id}`}</h2><span>Correction #{c.id}</span></div>
                                <p>Submitted by <strong>{c.author_username ?? `User #${c.user_id}`}</strong></p>
                                <p><Link href={`/movies/${c.movie_id}`}>View published film</Link></p>
                                <ul>{Object.entries(c.proposed_changes).map(([field, value]) => <li key={field}>
                                    <strong>{field === "people_roles" ? "Cast and crew" : field}</strong>:
                                    {field === "people_roles" && Array.isArray(value) && Array.isArray(c.original_values[field]) ?
                                      <CreditDiff before={c.original_values[field] as {person_id:number;role:string}[]}
                                        after={value as {person_id:number;role:string}[]} people={people}/>
                                      : <> {JSON.stringify(c.original_values[field])} → {JSON.stringify(value)}</>}
                                </li>)}</ul>
                                <label htmlFor={`reason-${key}`}>Reason for rejection</label>
                                <textarea id={`reason-${key}`} rows={2} maxLength={1000} value={reasons[key] ?? ""}
                                    onChange={event => setReasons(prev => ({ ...prev, [key]: event.target.value }))}/>
                                <div className="staff-item-actions">
                                    <button type="button" disabled={busy !== null} onClick={() => void decideCorrection(c.id, "approve")}>Approve</button>
                                    <button type="button" className="danger" disabled={busy !== null} onClick={() => void decideCorrection(c.id, "reject")}>Reject</button>
                                </div>
                            </article>;
                        })}</div>
                    ) : (
                        reviews.length === 0 ? <p className="staff-empty">No reviews awaiting moderation.</p> : (
                            <div className="staff-items">
                                {reviews.map((review) => {
                                    const key = `reviews-${review.id}`;
                                    return (
                                        <article className="staff-item" key={review.id}>
                                            <div className="staff-item-head">
                                                <h2>Review #{review.id}</h2>
                                                <span>Movie #{review.movie_id} · Rating {review.rating}/10</span>
                                            </div>
                                            <p>{review.content || "(No review text)"}</p>
                                            <small>Written by {review.author_username} · {new Date(review.created_at).toLocaleDateString()}</small>
                                            <label htmlFor={`reason-${key}`}>Reason for rejection</label>
                                            <textarea
                                                id={`reason-${key}`}
                                                rows={2}
                                                maxLength={1000}
                                                value={reasons[key] ?? ""}
                                                onChange={(event) => setReasons((prev) => ({ ...prev, [key]: event.target.value }))}
                                                placeholder="Required only when rejecting (10–1000 characters)"
                                            />
                                            <div className="staff-item-actions">
                                                <button type="button" disabled={busy !== null} onClick={() => void decide("reviews", review.id, "approve")}>Approve</button>
                                                <button type="button" className="danger" disabled={busy !== null} onClick={() => void decide("reviews", review.id, "reject")}>Reject</button>
                                            </div>
                                        </article>
                                    );
                                })}
                            </div>
                        )
                    )
                )}
            </section>
        </main>
    );
}

export default function ModerationPage() {
    return <StaffGate>{({ token }) => <ModerationDashboard token={token} />}</StaffGate>;
}
