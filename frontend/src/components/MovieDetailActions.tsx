"use client";

import Link from "next/link";
import { useEffect, useState, useSyncExternalStore } from "react";
import { apiRequest } from "@/lib/api";

type WatchlistEntry = { movie:  { id: number } };
type Rating = { id: number; rating: number };
type Review = { id: number; user_id: number; content: string | null; created_at: string; rating: number };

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
    const [myRating, setMyRating] = useState<Rating | null>(null);
    const [reviews, setReviews] = useState<Review[]>([]);
    const [message, setMessage] = useState("");
    const [pending, setPending] = useState(false);

    useEffect(() => {
        let mounted = true;
        const currentToken = token;
        apiRequest<Review[]>(`/movies/${movieId}/reviews`)
        .then(data => { if (mounted) setReviews(data); })
        .catch(() => { if (mounted) setMessage("Nie można pobrać recenzji."); });
    if (currentToken){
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
            setMessage(saved ? "Usunięto z watchlisty" : "Dodano do watchlisty");
        } catch (error) { setMessage(error instanceof Error ? error.message : "Błąd zapisu."); }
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
            setMessage("Ocena została zapisana.")
        } catch (error) { setMessage(error instanceof Error ? error.message: "Błąd zapisu oceny."); }
        finally { setPending(false); }
    }

    return(
        <section className="film-community" aria-label="Oceny i recenzje">
      <div className="film-controls">
        {token ? (
          <>
            <button type="button" disabled={pending} onClick={toggleWatchlist}>
              {saved ? "✓ Na watchliście" : "+ Dodaj do watchlisty"}
            </button>
            <div className="film-rate" aria-label="Oceń film">
              <span>Twoja ocena: {myRating?.rating ?? "—"}/10</span>
              <div>{Array.from({ length: 10 }, (_, index) => (
                <button key={index} type="button" disabled={pending} aria-label={`Oceń ${index + 1} na 10`}
                  aria-pressed={myRating?.rating === index + 1} onClick={() => void rate(index + 1)}>{index + 1}</button>
              ))}</div>
            </div>
          </>
        ) : <p>Aby oceniać i zapisywać filmy, <Link href="/profile">zaloguj się</Link>.</p>}
      </div>
      {message && <p role="status" className="film-message">{message}</p>}
      <h2>Recenzje społeczności</h2>
      {reviews.length === 0 ? <p>Brak zatwierdzonych recenzji.</p> : reviews.map(review => (
        <article className="film-review" key={review.id}>
          <strong>Użytkownik #{review.user_id} · ★ {review.rating}/10</strong>
          <p>{review.content || "Ocena bez recenzji."}</p>
          <small>{new Date(review.created_at).toLocaleDateString("pl-PL")}</small>
        </article>
      ))}
    </section>
    );
}
