import Link from "next/link";
export default function MovieNotFound() {
    return <main className="film-page"><div className="film-shell"><h1>Nie znaleziono filmu</h1><p>Film nie istnieje lub nie został zatwierdzony.</p><Link href="/discover">← Wróć do katalogu filmów</Link></div></main>;
}