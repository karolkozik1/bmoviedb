"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import "./submissions.css";

type Submission = {
     id: number;
     title: string;
     original_title: string | null;
     release_year: number | null;
     status: "pending" | "approved" | "rejected";
     rejection_reason: string | null;
     created_at: string;
};

const STATUS: Record<Submission["status"], string> = {
    pending: "Awaiting moderation",
    approved: "Approved",
    rejected: "Rejected",
};

export default function SubmissionsPage() {
    const [items, setItems] = useState<Submission[]>([]);
    const [loading, setLoading] = useState(true);
    const [signedOut, setSignedOut] = useState(false);
    const [error, setError] = useState("");
    
}