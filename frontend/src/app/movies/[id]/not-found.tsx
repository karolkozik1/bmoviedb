import Link from "next/link";
export default function MovieNotFound() {
    return <main className="film-page"><div className="film-shell"><h1>Movie not found</h1><p>This film does not exist or has not been approved.</p><Link href="/discover">← Back to the film catalogue</Link></div></main>;
}