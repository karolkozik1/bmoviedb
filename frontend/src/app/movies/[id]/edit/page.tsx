"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type SubmitEvent } from "react";
import StaffGate from "@/components/StaffGate";
import { apiRequest, ApiRequestError, type Genre, type Person, type StaffMovie } from "@/lib/api";
import "../../../moderation/staff.css"
import "../../../profile/submissions/submissions.css";
import "./editor.css";

type MovieForm = {
    title: string;
    original_title: string;
    description: string;
    release_year: string;
    duration_minutes: string;
    genre_ids: number[];
};

function fromMovie(movie: StaffMovie): MovieForm {
    return {
        title: movie.title,
        original_title: movie.original_title ?? "",
        description: movie.description ?? "",
        release_year: movie.release_year?.toString() ?? "",
        duration_minutes: movie.duration_minutes?.toString() ?? "",
        genre_ids: movie.genres.map(genre => genre.id),
    };
}

function getError(error: unknown): string {
    if (error instanceof ApiRequestError) {
        if (error.status === 403) return "You do not have permission to change this movie.";
        if (error.status === 404) return "The movie or person was not found.";
        if (error.status === 409) return "This action conflicts with an existing record.";
    }
    return error instanceof Error ? error.message : "An unexpected error occurred.";
}

function MovieEditor({ movieId, token }: { movieId: number; token: string }) {
    const [movie, setMovie] = useState<StaffMovie | null>(null);
    const [form, setForm] = useState<MovieForm | null>(null);
    const [genres, setGenres] = useState<Genre[]>([]);
    const [people, setPeople] = useState<Person[]>([]);
    const [personSearch, setPersonSearch] = useState("");
    const [personId, setPersonId] = useState("");
    const [role, setRole] = useState("actor");
    const [firstName, setFirstName] = useState("");
    const [lastName, setLastName] = useState("");
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");

    const refresh = useCallback(async () => {
        const item = await apiRequest<StaffMovie>(`/moderation/movies/${movieId}`, { token });
        setMovie(item);
        setForm(fromMovie(item));
    }, [movieId, token]);

    useEffect(() => {
        let active = true;
        void Promise.resolve().then(async () => {
            try {
                const [item, availableGenres, availablePeople] = await Promise.all([
                    apiRequest<StaffMovie>(`/moderation/movies/${movieId}`, { token }),
                    apiRequest<Genre[]>("/genres"),
                    apiRequest<Person[]>("/people"),
                ]);
                if (!active) return;
                setMovie(item);
                setForm(fromMovie(item));
                setGenres(availableGenres);
                setPeople(availablePeople);
            } catch (reason) {
                if (active) setError(getError(reason));
            } finally {
                if (active) setLoading(false);
            }
        });
        return () => { active = false; };
    }, [movieId, token]);

    async function save(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!form || busy) return;
        setBusy(true); setError(""); setNotice("");
        try{
            await apiRequest(`/movies/${movieId}`,{
                method: "PATCH", token,
                body: JSON.stringify({
                    title: form.title.trim(),
                    original_title: form.original_title.trim() || null,
                    description: form.description.trim() || null,
                    release_year: form.release_year ? Number(form.release_year) : null,
                    duration_minutes: form.duration_minutes ? Number(form.duration_minutes) : null,
                    genre_ids: form.genre_ids,
                }),
            });
            await refresh();
            setNotice("Movie details updated.");
        } catch (reason) { setError(getError(reason)); }
        finally { setBusy(false); }
    }

    async function addCredit(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!personId || busy) return;
        setBusy(true); setError(""); setNotice("");
        try {
            await apiRequest(`/movies/${movieId}/people`, {
                method: "POST", token,
                body: JSON.stringify({ person_id: Number(personId), role: role.trim() }),
            });
            await refresh();
            setNotice("Credit added.");
        } catch (reason) { setError(getError(reason)); }
        finally { setBusy(false); }
    }

    async function removeCredit(personIdToRemove: number, roleToRemove: string) {
        if (busy || !window.confirm(`Remove ${roleToRemove} credit?`)) return;
        setBusy(true); setError(""), setNotice("");
        try {
            await apiRequest(`/movies/${movieId}/people/${personIdToRemove}?role=${encodeURIComponent(roleToRemove)}`, {
                method: "DELETE", token,
            });
            await refresh();
            setNotice("Credit removed.");
        } catch (reason) { setError(getError(reason)); }
        finally { setBusy(false); }
    }

    async function createPerson(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault();
        if (busy) return;
        setBusy(true); setError(""); setNotice("");
        try {
            const created = await apiRequest<Person>("/people", {
                method: "POST", token,
                body: JSON.stringify({ first_name: firstName.trim(), last_name: lastName.trim() }),
            });
            setPeople(prev => [...prev, created]);
            setPersonId(String(created.id));
            setFirstName(""); setLastName("");
            setNotice("Person created. Select a role and add the credit above.");
        } catch (reason) { setError(getError(reason)); }
        finally { setBusy(false); }
    }

    const matches = people.filter(person =>
        `${person.first_name} ${person.last_name}`.toLocaleLowerCase().includes(personSearch.toLocaleLowerCase()),
    );

    return <main className="staff-page movie-editor">
    <Link href="/moderation" className="submission-back">← Moderation queue</Link>
    <div className="staff-heading">
      <span className="section-kicker">BMOVIEDB • STAFF</span>
      <h1>Edit movie and credits</h1>
      <p>Changes to approved movies are published immediately. Pending movies remain in the moderation queue.</p>
    </div>
    {loading && <p role="status">Loading movie details…</p>}
    {error && <p className="staff-error" role="alert">{error}</p>}
    {notice && <p className="staff-success" role="status">{notice}</p>}
    {movie && form && <>
      <p className="movie-editor-meta">Film #{movie.id} · Status: <strong>{movie.status}</strong> {movie.status === "approved" && <Link href={`/movies/${movie.id}`}>View published film</Link>}</p>
      <section className="staff-panel">
        <h2>Movie information</h2>
        <form className="movie-editor-form" onSubmit={save}>
          <label>Title *<input required maxLength={200} value={form.title} onChange={event => setForm(prev => prev && ({ ...prev, title: event.target.value }))} /></label>
          <label>Original title<input maxLength={200} value={form.original_title} onChange={event => setForm(prev => prev && ({ ...prev, original_title: event.target.value }))} /></label>
          <label>Description<textarea rows={5} value={form.description} onChange={event => setForm(prev => prev && ({ ...prev, description: event.target.value }))} /></label>
          <div className="movie-editor-grid">
            <label>Release year<input type="number" min="1800" max="2100" value={form.release_year} onChange={event => setForm(prev => prev && ({ ...prev, release_year: event.target.value }))} /></label>
            <label>Duration (minutes)<input type="number" min="1" max="1000" value={form.duration_minutes} onChange={event => setForm(prev => prev && ({ ...prev, duration_minutes: event.target.value }))} /></label>
          </div>
          <fieldset><legend>Genres</legend><div className="movie-editor-genres">{genres.map(genre => <label key={genre.id}><input type="checkbox" checked={form.genre_ids.includes(genre.id)} onChange={event => setForm(prev => prev && ({ ...prev, genre_ids: event.target.checked ? [...prev.genre_ids, genre.id] : prev.genre_ids.filter(id => id !== genre.id) }))} /> {genre.name}</label>)}</div></fieldset>
          <button type="submit" disabled={busy || !form.title.trim()}>{busy ? "Saving…" : "Save movie"}</button>
        </form>
      </section>
      <section className="staff-panel">
        <h2>Cast and crew</h2>
        {movie.people_roles.length ? <ul className="movie-editor-credits">{movie.people_roles.map((credit, index) => <li key={`${credit.person.id}-${credit.role}-${index}`}>
          <span>{credit.person.first_name} {credit.person.last_name} — <strong>{credit.role}</strong></span>
          <button type="button" disabled={busy} onClick={() => void removeCredit(credit.person.id, credit.role)}>Remove</button>
        </li>)}</ul> : <p>No credits assigned.</p>}
        <form className="movie-editor-form" onSubmit={addCredit}>
          <h3>Add a person to the movie</h3>
          <label>Filter existing people<input value={personSearch} placeholder="Search by first or last name" onChange={event => setPersonSearch(event.target.value)} /></label>
          <label>Person<select required value={personId} onChange={event => setPersonId(event.target.value)}><option value="">Select a person</option>{matches.map(person => <option value={person.id} key={person.id}>{person.first_name} {person.last_name} (#{person.id})</option>)}</select></label>
          <label>Role<select value={role} onChange={event => setRole(event.target.value)}><option value="actor">Actor</option><option value="director">Director</option><option value="writer">Writer</option><option value="producer">Producer</option><option value="composer">Composer</option><option value="cinematographer">Cinematographer</option><option value="editor">Editor</option></select></label>
          <button type="submit" disabled={busy || !personId}>Add credit</button>
        </form>
        <form className="movie-editor-form" onSubmit={createPerson}>
          <h3>Create a person</h3>
          <div className="movie-editor-grid">
            <label>First name<input required minLength={2} maxLength={100} value={firstName} onChange={event => setFirstName(event.target.value)} /></label>
            <label>Last name<input required minLength={2} maxLength={100} value={lastName} onChange={event => setLastName(event.target.value)} /></label>
          </div>
          <button type="submit" disabled={busy || firstName.trim().length < 2 || lastName.trim().length < 2}>Create person</button>
        </form>
      </section>
    </>}
  </main>;
}

export default function EditMoviePage() {
  const params = useParams<{ id: string }>();
  const movieId = Number(params.id);
  return <StaffGate>{({ token }) => Number.isSafeInteger(movieId) && movieId > 0
    ? <MovieEditor movieId={movieId} token={token} />
    : <main className="staff-page"><p>Invalid movie ID.</p></main>}
  </StaffGate>;
}
