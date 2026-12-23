"use client";

import Link from "next/link";
import { useEffect, useState, useSyncExternalStore } from "react";
import { apiRequest } from "@/lib/api";

type WatchlistEntry = { movie:  { id: number } };
type Rating = { id: number; rating: number };
type Review = { id: number; user_id: number; author_username: string; content: string | null; created_at: string; rating: number };

function subscribeToken(callback: () => void) {
  window.addEventListener("storage", callback);

  return() => {
    window.removeEventListener("storage", callback);
  };
}

function getTokenSnapshot(): string | null {
  return localStorage.getItem("bmoviedb_token");
}

function getServerTokenSnapshot(): string | null {
  return null;
}

export default function MovieDetailActions({ movieId }: { movieId: number }) {
    const token = useSyncExternalStore(subscribeToken, getTokenSnapshot, getServerTokenSnapshot);
    const [saved, setSaved] = useState(false);
    const [canEdit, setCanEdit] = useState(false);
    const [myRating, setMyRating] = useState<Rating | null>(null);
    const [reviews, setReviews] = useState<Review[]>([]);
    const [message, setMessage] = useState("");
    const [pending, setPending] = useState(false);

    useEffect(() => {
        let mounted = true;
        const currentToken = token;
        apiRequest<Review[]>(`/movies/${movieId}/reviews`)
        .then(data => { if (mounted) setReviews(data); })
        .catch(() => { if (mounted) setMessage("Unable to load reviews."); });
    if (currentToken){
        apiRequest<{ role?: string }>("/users/me", { token: currentToken })
        .then(user => { if (mounted) setCanEdit(user.role === "moderator" || user.role === "admin"); })
          .catch(() => { if (mounted) setCanEdit(false); });
        apiRequest<WatchlistEntry[]>("/users/me/watchlist", { token: currentToken })
        .then(data => { if (mounted) setSaved(data.some(entry => entry.movie.id === movieId)); })
        .catch(() => {});
        apiRequest<Rating | null>(`/movies/${movieId}/ratings/me`, { token: currentToken })
        .then(data => { if (mounted) setMyRating(data); })
        .catch(() => {});
    }
    return () => { mounted = false; };
    }, [movieId, token]);

    async function toggleWatchlist() {
        if (!token || pending) return;
        setPending(true); setMessage("");
        try {
            await apiRequest(`/users/me/watchlist/${movieId}`, {
                token, method: saved ? "DELETE" : "POST",
            });
            setSaved(!saved);
            setMessage(saved ? "Removed from your watchlist." : "Added to your watchlist.");
        } catch (error) { setMessage(error instanceof Error ? error.message : "Unable to save."); }
        finally { setPending(false); }
    }

    async function rate(value:number) {
        if (!token || pending) return;
        setPending(true); setMessage("");
        try{
            const rating = await apiRequest<Rating>(`/movies/${movieId}/ratings`, {
                method: "POST", token, body: JSON.stringify({ rating: value })
            });
            setMyRating(rating);
            setMessage("Your rating has been saved.")
        } catch (error) { setMessage(error instanceof Error ? error.message: "Unable to save your rating."); }
        finally { setPending(false); }
    }

    return(
        <section className="film-community" aria-label="Ratings and reviews">
          {canEdit && <p><Link href={`/movies/${movieId}/edit`}>Edit movie and credits →</Link></p>}
      <div className="film-controls">
        {token ? (
          <>
            <button type="button" disabled={pending} onClick={toggleWatchlist}>
              {saved ? "✓ In your watchlist" : "+ Add to watchlist"}
            </button>
            <div className="film-rate" aria-label="Rate this film">
              <span>Your rating: {myRating?.rating ?? "—"}/10</span>
              <div>{Array.from({ length: 10 }, (_, index) => (
                <button key={index} type="button" disabled={pending} aria-label={`Rate ${index + 1} out of 10`}
                  aria-pressed={myRating?.rating === index + 1} onClick={() => void rate(index + 1)}>{index + 1}</button>
              ))}</div>
            </div>
          </>
        ) : <p>To rate and save films, <Link href="/profile">sign in</Link>.</p>}
      </div>
      {message && <p role="status" className="film-message">{message}</p>}
      <h2>Community reviews</h2>
      {reviews.length === 0 ? <p>No approved reviews yet.</p> : reviews.map(review => (
        <article className="film-review" key={review.id}>
          <strong>User {review.author_username} · ★ {review.rating}/10</strong>
          <p>{review.content || "Rated without a written review."}</p>
          <small>{new Date(review.created_at).toLocaleDateString("en-US")}</small>
        </article>
      ))}
    </section>
    );
}
