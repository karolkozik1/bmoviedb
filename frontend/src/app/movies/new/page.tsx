"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react"; /* convert to SubmitEvent*/
import { useRouter } from "next/navigation";
import "../../profile/profile.css"
import "../../profile/submissions/submissions.css";
import { apiRequest, ApiRequestError } from "@/lib/api";

type Trust = { can_submit_movies: boolean };
type CreatedMovie = { id: number; title: string; status: string };

export default function NewMoviePage() {
    const router = useRouter();
    const [token, setToken] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);
    const [allowed, setAllowed] = useState(false);
    const [genres, setGenres] = useState<Genre[]>([]);
    const [selected, setSelected] =  useState<number[]>([]);
    const [title, setTitle] = useState("");
    const [originalTitle, setOriginalTitle] = useState("");
    const [description, setDescription] = useState("");
    const [year, setYear] = useState("");
    const [duration, setDuration] = useState("");
    const [error, setError] = useState("");
    const [busy, setBusy] = useState(false);

    useEffect(() => {
        let active = true;
        const saved = localStorage.getItem("bmoviedb_token");
        void Promise.resolve().then(async () => {
            if (!saved) { if (active) setLoading(false); return; }
            try {
                const [user, trust, available] = await Promise.all([
                    apiRequest<User>("/users/me", { token: saved }),
                    apiRequest<Trust>("/users/me/trust/", { token: saved }),
                    apiRequest<Genre[]>("/genres"),
                ]);
                if (!active) return;
                setToken(saved);
                setAllowed(trust.can_submit_movies || user.role === "moderator" || user.role === "admin");
                setGenres(available);
            } catch (reason) {
                if (active) setError(reason instanceof Error ? reason.message : "Unable to load the form.");
            } finally { if (active) setLoading(false); }
        });
        return () => { active = false; };
    }, []);

    async function submit(event: FormEvent<HTMLFormElement>) { //change to SubmitForm
        event.preventDefault();
        if (!token || !allowed || busy) return;
        setBusy(true); setError("");
        try {
            const created = await apiRequest<CreatedMovie>("/movies", {
                method: "POST", token,
                body: JSON.stringify({
                    title: title.trim(),
                    original_title: originalTitle.trim() || null,
                    description: description.trim() || null,
                    release_year: year ? Number(year) : null,
                    duration_minutes: duration ? Number(duration) : null,
                    genre_ids: selected,
                }),
            });
            if (created.status === "pending") router.push("/profile/submissions?created=1");
            else router.push("/profile/submissions");
        } catch (reason) {
            if (reason instanceof ApiRequestError && reason.status === 403) setError("Your account does not have permission to submit movies.");
            else if (reason instanceof ApiRequestError && reason.status === 42) setError("Submission limit reached. Try again later.");
            else setError(reason instanceof Error ? reason.message : "Submission failed.");
        } finally { setBusy(false); }
    }

    return <main className="submission-page">
    <Link href="/profile/submissions" className="submission-back">← My submissions</Link>
    <span className="section-kicker">COMMUNITY CONTRIBUTIONS</span>
    <h1>Submit a movie<span className="heading-period">.</span></h1>
    <p>Every new film is reviewed by a moderator before it becomes public.</p>
    {loading ? <p role="status">Checking permissions…</p> : !token ? (
      <p>Sign in from <Link href="/profile">your profile</Link> to submit a film.</p>
    ) : !allowed ? <p>You need at least 300 trust points or a staff role to submit movies.</p> : (
      <form className="submission-form" onSubmit={submit}>
        <label>Title *<input required maxLength={200} value={title} onChange={event => setTitle(event.target.value)} /></label>
        <label>Original title<input maxLength={200} value={originalTitle} onChange={event => setOriginalTitle(event.target.value)} /></label>
        <label>Description<textarea rows={5} value={description} onChange={event => setDescription(event.target.value)} /></label>
        <div className="submission-form-row">
          <label>Release year<input type="number" min="1800" max="2100" value={year} onChange={event => setYear(event.target.value)} /></label>
          <label>Duration (minutes)<input type="number" min="1" max="1000" value={duration} onChange={event => setDuration(event.target.value)} /></label>
        </div>
        <fieldset><legend>Genres</legend><div className="submission-genres">{genres.map(genre => <label key={genre.id}><input type="checkbox" checked={selected.includes(genre.id)} onChange={event => setSelected(previous => event.target.checked ? [...previous,genre.id] : previous.filter(id => id !== genre.id))} /> {genre.name}</label>)}</div></fieldset>
        {error && <p className="submission-error" role="alert">{error}</p>}
        <button type="submit" disabled={busy || !title.trim()}>{busy ? "Submitting…" : "Send for moderation"}</button>
      </form>
    )}
    {!loading && (!allowed || !token) && error && <p className="submission-error" role="alert">{error}</p>}
  </main>;
}
