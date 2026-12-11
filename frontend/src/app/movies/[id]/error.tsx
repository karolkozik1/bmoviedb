"use client";
export default function MovieError({ reset }: { error: Error; reset: () => void }){
    return <main className="film-page"><div className="film-shell"><h1>Nie udało się pobrać filmu</h1><p>Sprawdź połączenie z API FastAPI.</p><button onClick={reset}>Spróbuj ponownie</button></div></main>;
}