"use client";
export default function MovieError({ reset }: { error: Error; reset: () => void }){
    return <main className="film-page"><div className="film-shell"><h1>Unable to load the film</h1><p>Check your connection to the FastAPI server.</p><button onClick={reset}>Try again</button></div></main>;
}