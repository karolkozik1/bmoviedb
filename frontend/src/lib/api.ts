const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Genre = { id: number; name: string };

export type Person = {
  id: number;
  first_name: string;
  last_name: string;
};
export type MoviePersonRole = { person: Person; role: string };
export type StaffMovie = Movie & {
  status: "pending" | "approved" | "rejected";
  rejection_reason: string | null;
  people_roles: MoviePersonRole[];
  release_date: string | null;
};

export type Movie = {
  id: number;
  title: string;
  original_title: string | null;
  description: string | null;
  release_year: number | null;
  duration_minutes: number | null;
  rating: number | null;
  average_rating: number | null;
  rating_count: number;
  genres: Genre[];
  people_roles?: MoviePersonRole[];
};

export type User = {
  id: number;
  username: string;
  email: string;
  role?: "user" | "moderator" | "admin";
};
export type Rating = { id: number; rating: number };
export type Review = {
  id: number;
  user_id: number;
  author_username: string;
  content: string | null;
  status: string;
  created_at: string;
};

export class ApiRequestError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message);
    this.name = "ApiRequestError";
  }
}

type RequestOptions = Omit<RequestInit, "headers"> & {
  token?: string | null;
  headers?: HeadersInit;
};

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { token, headers: extraHeaders, ...requestOptions } = options;
  const headers = new Headers(extraHeaders);
  if (requestOptions.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_URL}${path}`, {
    ...requestOptions,
    headers,
  });

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    throw new ApiRequestError(
      typeof detail === "string"
        ? detail
        : `Request failed (${response.status})`,
      response.status,
    );
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export type CreditProposal = { person_id: number; role: string };
export type MovieCorrection = {
  id: number;
  movie_id: number;
  movie_title: string | null;
  user_id: number;
  author_username: string | null;
  reviewer_id: number | null;
  proposed_changes: Record<string, unknown>;
  original_values: Record<string, unknown>;
  status: "pending" | "approved" | "rejected";
  rejection_reason: string | null;
  created_at: string;
  reviewed_at: string | null;
};
