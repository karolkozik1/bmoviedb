import { notFound } from "next/navigation";
import Link from "next/link";
import type { Metadata } from "next";
import type { Movie } from "@/lib/api";
import { movieArtworkUrl } from "@/lib/artwork";
import MovieDetailActions from "@/components/MovieDetailActions";

const API_URL = process.env.API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function getMovie(id: string): Promise<Movie | null> {
    if (!/^\d+$/.test(id)) return null;
    try {
        const response = await fetch(`${API_URL}/movies/${id}`, { cache: "no-store"});
        if (response.status === 404) return null;
        if (!response.ok) throw new Error(`Backend returned ${response.status}`);
        return (await response.json()) as Movie;
    } catch (error) {
        //Don't turn temporary backend errors into permanent 404 pages.
        if (error instanceof Error &&  error.message.startsWith("Backend returned")) throw error;
        throw new Error("Nie można połączyć się z API filmów.", { cause: error });
    }
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
    const { id } = await params;
    const movie = await getMovie(id);
    return { title: movie ? `${movie.title} - BMovieDb` : "Nie znaleziono filmu BMovieDb" };
}

export default async function MoviePage({ params }: { params: Promise<{ id: string }> }) {
    const { id } = await params;
    const movie = await getMovie(id);
    if (!movie) notFound();
    const rating = movie.average_rating ?? movie.rating;
    return(
    <main className="film-page">
      <div className="film-shell">
        <Link href="/discover" className="film-back">← Wróć do katalogu filmów</Link>
        <div className="film-layout">
          <div className="film-poster" role="img" aria-label={`Ilustracja zastępcza filmu ${movie.title}`}
            style={{ backgroundImage: `url('${movieArtworkUrl(movie.id)}')` }} />
          <div className="film-body">
            <span className="film-eyebrow">BMOVIEDB / FILM</span>
            <h1>{movie.title}</h1>
            {movie.original_title && movie.original_title !== movie.title &&
              <p className="film-original">Tytuł oryginalny: {movie.original_title}</p>}
            <div className="film-meta">
              <span>{movie.release_year ?? "Rok nieznany"}</span>
              {movie.duration_minutes && <span>{movie.duration_minutes} min</span>}
              <span>★ {rating == null ? "Brak ocen" : rating.toFixed(1)} ({movie.rating_count} ocen)</span>
            </div>
            <div className="film-genres">{movie.genres.map(genre => <span key={genre.id}>{genre.name}</span>)}</div>
            <h2>Opis</h2>
            <p className="film-description">{movie.description || "Opis filmu nie jest jeszcze dostępny."}</p>
            <MovieDetailActions movieId={movie.id} />
          </div>
        </div>
      </div>
    </main>
    );
}