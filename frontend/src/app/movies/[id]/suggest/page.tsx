"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState, type SubmitEvent } from "react";
import { apiRequest, type Genre, type Movie, type Person, type CreditProposal } from "@/lib/api";
import "../../../profile/submissions/submissions.css";

export default function SuggestCorrectionPage() {
    const params = useParams<{ id: string }>();
    const movieId = Number(params.id);
    const router = useRouter();
    const [token, setToken] = useState<string | null>(null);
    const [movie, setMovie] = useState<Movie | null>(null);
    const [genres, setGenres] = useState<Genre[]>([]);
    const [people, setPeople] = useState<Person[]>([]);
    const [credits, setCredits] = useState<CreditProposal[]>([]);
    const [personId, setPersonId] = useState("");
    const [creditRole, setCreditRole] = useState("actor");
    const [allowed, setAllowed] = useState(false);
    const [form, setForm] = useState({ title: "", original_title: "", description: "", release_year: "", duration_minutes: "", genre_ids: [] as number[] });
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");

    useEffect(() => {
        let active = true;
        const saved = localStorage.getItem("bmoviedb_token");
        void Promise.resolve().then(async () => {
            try {
                const [film, available, availablePeople] = await Promise.all([
                    apiRequest<Movie>(`/movies/${movieId}`), apiRequest<Genre[]>("/genres"),
                    apiRequest<Person[]>("/people"),
                ]);
                if (!active) return;
                setMovie(film);
                setGenres(available);
                setPeople(availablePeople);
                setCredits((film.people_roles ?? []).map(item => ({ person_id: item.person.id, role: item.role })));
                setForm({ title: film.title, original_title: film.original_title ?? "", description: film.description ?? "",
                    release_year: film.release_year?.toString() ?? "", duration_minutes: film.duration_minutes?.toString() ?? "",
                    genre_ids: film.genres.map(g => g.id) });
                if (saved) {
                    const trust = await apiRequest<{ can_submit_movies: boolean }>("/users/me/trust/", { token: saved });
                    if (active) { setAllowed(trust.can_submit_movies); setToken(saved); }
                }
            } catch (reason) {
                if (active) setError(reason instanceof Error ? reason.message : "Unable to load film.");
            } finally { if (active) setLoading(false); }
        });
        return () => { active = false; };
    }, [movieId]);

    async function submit(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!movie || !token || !allowed || busy) return;
        const changes: Record<string, unknown> = {};
        const proposed = {
            title: form.title.trim(), original_title: form.original_title.trim() || null,
            description: form.description.trim() || null,
            release_year: form.release_year ? Number(form.release_year) : null,
            duration_minutes: form.duration_minutes ? Number(form.duration_minutes) : null,
            genre_ids: [...form.genre_ids].sort((a,b) => a-b),
            people_roles: [...credits].sort((a,b) => a.person_id-b.person_id || a.role.localeCompare(b.role)),
        };
        const original = {
            title: movie.title, original_title: movie.original_title,
            description: movie.description, release_year: movie.release_year,
            duration_minutes: movie.duration_minutes,
            genre_ids: movie.genres.map(g => g.id).sort((a,b) => a-b),
            people_roles: (movie.people_roles ?? []).map(item => ({ person_id: item.person.id, role: item.role}))
            .sort((a,b) => a.person_id-b.person_id || a.role.localeCompare(b.role)),
        };
        for (const key of Object.keys(proposed) as (keyof typeof proposed)[]) {
            if (JSON.stringify(proposed[key]) !== JSON.stringify(original[key])) changes[key] = proposed[key];
        }
        if (Object.keys(changes).length === 0) { setError("Change at least one field before submitting."); return; }
        setError(""); setBusy(true);
        try {
            await apiRequest(`/movies/${movieId}/corrections`, { method: "POST", token, body: JSON.stringify({ changes }) });
            router.push("/profile/corrections");
        } catch (reason) { setError(reason instanceof Error ? reason.message : "Submission failed."); }
        finally { setBusy(false); }
    }

    return <main className="submission-page">
    <Link href={`/movies/${movieId}`} className="submission-back">← Back to film</Link>
    <div className="account-heading"><span className="section-kicker">COMMUNITY CONTRIBUTIONS</span>
      <h1>Suggest a correction<span className="heading-period">.</span></h1>
      <p>Changes will only be published after moderator approval.</p></div>
    {loading && <p role="status">Loading…</p>}
    {error && <p className="submission-error" role="alert">{error}</p>}
    {!loading && !allowed && <p>Only trusted users (300 points or more) and staff can propose corrections. <Link href="/profile">Sign in or view your trust level</Link>.</p>}
    {!loading && allowed && movie && <form onSubmit={submit} className="submission-form">
      <label>Title *<input required maxLength={200} value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))}/></label>
      <label>Original title<input maxLength={200} value={form.original_title} onChange={e => setForm(f => ({ ...f, original_title: e.target.value }))}/></label>
      <label>Description<textarea maxLength={20000} rows={5} value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))}/></label>
      <div className="submission-form-row">
        <label>Release year<input type="number" min={1800} max={2100} value={form.release_year} onChange={e => setForm(f => ({ ...f, release_year: e.target.value }))}/></label>
        <label>Duration (minutes)<input type="number" min={1} max={1000} value={form.duration_minutes} onChange={e => setForm(f => ({ ...f, duration_minutes: e.target.value }))}/></label>
      </div>
      <fieldset><legend>Genres</legend><div className="submission-genres">
        {genres.map(g => <label key={g.id}><input type="checkbox" checked={form.genre_ids.includes(g.id)}
          onChange={e => setForm(f => ({ ...f, genre_ids: e.target.checked ? [...f.genre_ids,g.id] : f.genre_ids.filter(id => id !== g.id) }))}/> {g.name}</label>)}
      </div></fieldset>
      <fieldset><legend>Cast and crew corrections</legend>
        <p>Propose adding or removing credits. They will be published only after approval.</p>
        <ul>{credits.map((credit, index) => {
          const person = people.find(item => item.id === credit.person_id);
          return <li key={`${credit.person_id}-${credit.role}-${index}`}>
            {person ? `${person.first_name} ${person.last_name}` : `Person #${credit.person_id}`} — {credit.role}{" "}
            <button type="button" disabled={busy} onClick={() => setCredits(previous => previous.filter((_, i) => i !== index))}>Remove</button>
          </li>;
        })}</ul>
        <div className="submission-form-row">
          <label>Person<select value={personId} onChange={event => setPersonId(event.target.value)}>
            <option value="">Select a person</option>
            {people.map(person => <option key={person.id} value={person.id}>{person.first_name} {person.last_name}</option>)}
          </select></label>
          <label>Role<select value={creditRole} onChange={event => setCreditRole(event.target.value)}>
            {['actor','director','writer','producer','cinematographer','editor','composer'].map(item => <option key={item} value={item}>{item}</option>)}
          </select></label>
        </div>
        <button type="button" disabled={busy || !personId || credits.some(item => item.person_id === Number(personId) && item.role === creditRole)}
          onClick={() => setCredits(previous => [...previous, { person_id: Number(personId), role: creditRole }])}>Add suggested credit</button>
      </fieldset>
      <button type="submit" disabled={busy}>{busy ? "Submitting…" : "Submit for moderation"}</button>
    </form>}
  </main>;
}
