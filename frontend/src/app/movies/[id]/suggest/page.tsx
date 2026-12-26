"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState, type SubmitEvent } from "react";
import { apiRequest, type Genre, type Movie } from "@/lib/api";
import "../../../profile/submissions/submissions.css";

export default function SuggestCorrectionPage() {
    const params = useParams<{ id: string }>();
    const movieId = Number(params.id);
    const router = useRouter();
    const [token, setToken] = useState<string | null>(null);
    const [movie, setMovie] = useState<Movie | null>(null);
    const [genres, setGenres] = useState<Genre[]>([]);
    const [allowed, setAllowed] = useState(false);
    const [form, setForm] = useState({ title: "", original_title: "", description: "", release_year: "", duration_minutes: "", genre_ids: [] as number[] });
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");

    
}