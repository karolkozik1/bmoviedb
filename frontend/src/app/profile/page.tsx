"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type SubmitEvent, useCallback, useEffect, useState } from "react";
import { ApiRequestError, apiRequest, User } from "@/lib/api";
import "./profile.css";

type Profile = User & {
  role: "user" | "moderator" | "admin";
  trust_score: number;
  created_at: string;
};

type TrustSummary = {
  user_id: number;
  trust_score: number;
  trust_level: string;
  can_submit_movies: boolean;
};

type TrustEvent = {
  id: number;
  event_type: string;
  source_id: string;
  points: number;
  score_after: number;
  created_at: string;
};

type FormName = "username" | "email" | "password";
type Feedback = { kind: "success" | "error"; text: string };

type WatchlistEntry = { movie: { id: number } };

const TRUST_LABELS: Record<string, string> = {
  new: "New member",
  active: "Active member",
  trusted: "Trusted contributor",
  high_trust: "Highly trusted contributor",
};

const EVENT_LABELS: Record<string, string> = {
  review_approved: "Review approved",
  watchlist_added: "Film added to watchlist",
  movie_approved: "Movie submission approved",
  movie_rated: "Movie rated",
  correction_approved: "Correction approved",
  movie_rejected: "Movie submission rejected",
  rule_violation: "Rule violation",
};

function errorMessage(error: unknown): string {
  if (!(error instanceof Error)) return "Something went wrong. Please try again.";
  if (error instanceof ApiRequestError && error.status === 429) return "Too many requests. Please try again later.";
  if (error instanceof ApiRequestError && error.status === 422) return "Please check the information you entered.";
  return error.message;
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : new Intl.DateTimeFormat("en-US", { dateStyle: "medium" }).format(date);
}

function nextTrustLevel(score: number): { label: string; remaining: number; progress: number } | null {
  if (score >= 700) return null;
  const lower = score >= 300 ? 300 : score >= 100 ? 100 : 0;
  const upper = score >= 300 ? 700 : score >= 100 ? 300 : 100;
  return {
    label: TRUST_LABELS[score >= 300 ? "high_trust" : score >= 100 ? "trusted" : "active"],
    remaining: upper - score,
    progress: Math.max(0, Math.min(100, ((score - lower) / (upper - lower)) * 100)),
  };
}

export default function ProfilePage() {
  const router = useRouter();
  const [user, setUser] = useState<Profile | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [watchlistCount, setWatchlistCount] = useState(0);
  const [trust, setTrust] = useState<TrustSummary | null>(null);
  const [history, setHistory] = useState<TrustEvent[]>([]);
  const [additionalError, setAdditionalError] = useState("");
  const [loading, setLoading] = useState(true);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [activeForm, setActiveForm] = useState<FormName | null>(null);
  const [feedback, setFeedback] = useState<Partial<Record<FormName,Feedback>>>({});
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [emailPassword, setEmailPassword] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  function clearSession() {
    window.localStorage.removeItem("bmoviedb_token");
    window.dispatchEvent(new Event("bmoviedb:auth-changed"));
    setToken(null);
    setUser(null);
    setTrust(null);
    setHistory([]);
    setWatchlistCount(0);
  }

  const loadAccount = useCallback(async (accessToken: string, isActive: () => boolean) => {
    // Profile determines authentication. Failure of secondary endpoints must not log out the user.
    const profile = await apiRequest<Profile>("/users/me", { token: accessToken });
    if (!isActive()) return;
    setUser(profile);
    setToken(accessToken);
    setUsername(profile.username);
    setEmail(profile.email);
    setAdditionalError("");

    const results = await Promise.allSettled([
      apiRequest<WatchlistEntry[]>("/users/me/watchlist", { token: accessToken }),
      apiRequest<TrustSummary>("/users/me/trust/", { token: accessToken }),
      apiRequest<TrustEvent[]>("/users/me/trust/history", { token: accessToken }),
    ] as const);
    if (!isActive()) return;

    if (results[0].status === "fulfilled") setWatchlistCount(results[0].value.length);
    if (results[1].status === "fulfilled") setTrust(results[1].value);
    if (results[2].status === "fulfilled") setHistory(results[2].value);
    if (results.some((result) => result.status === "rejected")) {
      setAdditionalError("Some account statistics could not be loaded. Your account is still signed in.");
    }
  }, []);

  useEffect(() => {
    let active = true;
    const accessToken = window.localStorage.getItem("bmoviedb_token");

    void Promise.resolve().then(async () => {
      if (!accessToken) {
        if (active) setLoading(false);
        return;
      }

      try {
        await loadAccount(accessToken, () => active);
      } catch (requestError) {
        if (active) {
          if (requestError instanceof ApiRequestError && requestError.status === 401){
            window.localStorage.removeItem("bmoviedb_token");
            setError("Your session has expired. Please sign in again.");           
          } else {
            //Do not discard a valid session because of a temporary backend/network failure.
            setError(errorMessage(requestError));
          }
        }
      } finally {
        if (active) setLoading(false);
      }
    });

    return () => { active = false; };
  }, [loadAccount]);

  async function submitAuth(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const values = new FormData(event.currentTarget);
    const loginEmail = String(values.get("email") ?? "");
    const password = String(values.get("password") ?? "");

    try {
      if (authMode === "register") {
        await apiRequest("/auth/register", {
          method: "POST",
          body: JSON.stringify({username: values.get("username"), email: loginEmail, password}),
        });
      }
      const result = await apiRequest<{ access_token: string }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: loginEmail, password }),
      });
      window.localStorage.setItem("bmoviedb_token", result.access_token);
      await loadAccount(result.access_token, () => true);
      window.dispatchEvent(new Event("bmoviedb:auth-changed"));
      setError("");
    } catch (requestError) {
      setError(errorMessage(requestError));
    }finally{
      setBusy(false);
    }
  }

  function signOut() {
    clearSession();
    setError("");
    router.push("/discover");
  }
  
  async function submitUsername(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !user) return;
    setFeedback((previous) => ({ ...previous, username: undefined }));
    if (username.trim() === user.username) {
      setFeedback((previous) => ({
        ...previous,
        username: { kind: "error", text: "Choose a different username." },
      }));
      return;
    }
    setActiveForm("username");
    try {
      const updated = await apiRequest<Profile>("/users/me", {
        method: "PATCH",
        token,
        body: JSON.stringify({ username: username.trim() }),
      });
      setUser(updated);
      setUsername(updated.username);
      window.dispatchEvent(new Event("bmoviedb:auth-changed"));
      setFeedback((previous) => ({
        ...previous,
        username: { kind: "success", text: "Username updated." },
      }));
    } catch (requestError) {
      setFeedback((previous) => ({
        ...previous,
        username: { kind: "error", text: errorMessage(requestError) },
      }));
    } finally {
      setActiveForm(null);
    }
  }


  async function submitEmail(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setFeedback((previous) => ({ ...previous, email: undefined }));
    setActiveForm("email");
    try {
      const updated = await apiRequest<Profile>("/users/me/email", {
        method: "PATCH",
        token,
        body: JSON.stringify({
          new_email: email.trim(),
          current_password: emailPassword,
        }),
      });
      setUser(updated);
      setEmail(updated.email);
      setEmailPassword("");
      setFeedback((previous) => ({
        ...previous,
        email: {
          kind: "success",
          text: "Email address updated. Use your new address when signing in.",
        },
      }));
    } catch (requestError) {
      setFeedback((previous) => ({
        ...previous,
        email: { kind: "error", text: errorMessage(requestError) },
      }));
    } finally {
      setActiveForm(null);
    }
  }


  async function submitPassword(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    if (newPassword !== confirmPassword) {
      setFeedback((previous) => ({
        ...previous,
        password: { kind: "error", text: "New passwords do not match." },
      }));
      return;
    }
    setFeedback((previous) => ({ ...previous, password: undefined }));
    setActiveForm("password");
    try {
      await apiRequest<void>("/users/me/password", {
        method: "PATCH",
        token,
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setFeedback((previous) => ({
        ...previous,
        password: { kind: "success", text: "Password updated successfully." },
      }));
    } catch (requestError) {
      setFeedback((previous) => ({
        ...previous,
        password: { kind: "error", text: errorMessage(requestError) },
      }));
    } finally {
      setActiveForm(null);
    }
  }

  const score = trust?.trust_score ?? user?.trust_score ?? 0;
  const trustLevel = trust?.trust_level ?? (score >= 700 ? "high_trust": score >= 300 ? "trusted" : score >= 100 ? "active" : "new");
  const nextLevel = nextTrustLevel(score);


  return (
    <main className="account-page">
      <div className="account-heading">
        <span className="section-kicker">YOUR CORNER OF THE ARCHIVE</span>
        <h1>{user ? "Your profile" : "Find your people."}</h1>
        <p>A little space for your films, your notes, and your own particular taste.</p>
      </div>

      {loading ? (
        <div className="account-loading" role="status">Opening your file…</div>
      ) : user ? (
        <div className="account-sections">
          <section className="profile-card" aria-label="Account overview">
            <div className="profile-identity">
              <span className="profile-avatar" aria-hidden="true">{user.username.slice(0, 1).toUpperCase()}</span>
              <div>
                <span className="section-kicker">B-MOVIE CLUB MEMBER</span>
                <h2>{user.username}</h2>
                <p>{user.email}</p>
              </div>
            </div>
            <div className="profile-facts">
              <div><span>Membership</span><strong>{user.role}</strong></div>
              <div><span>Trust score</span><strong>{score}</strong></div>
              <div><span>Here since</span><strong>{new Date(user.created_at).getUTCFullYear()}</strong></div>
            </div>
            <Link className="watchlist-panel" href="/profile/watchlist">
              <span className="watchlist-panel-icon" aria-hidden="true">✳</span>
              <span><strong>Your watchlist</strong><small>Films you mean to get around to</small></span>
              <span className="watchlist-total">{watchlistCount}</span>
            </Link>
            {(user.role === "moderator" || user.role === "admin") && (
              <div className="profile-actions" aria-label="Staff pages">
                <Link href="/moderation">Moderation queue →</Link>
                {user.role === "admin" && <Link href="/admin">User administration →</Link>}
              </div>
            )}
            <div className="profile-actions">
              <Link href="/profile/submissions">Your movie submissions →</Link>
              <Link href="/profile/corrections">Your correction proposals →</Link>
              {(trust?.can_submit_movies || user.role === "moderator" || user.role === "admin") && <Link href="/movies/new">Submit a movie →</Link>}
            </div>
            <div className="profile-actions">
              <Link href="/discover">Back to discovering <span aria-hidden="true">→</span></Link>
              <button type="button" onClick={signOut}>Sign out</button>
            </div>
          </section>

          {additionalError && <p className="profile-info-warning" role="status">{additionalError}</p>}

          <section className="profile-settings" aria-labelledby="account-settings-title">
            <div className="profile-section-heading">
              <span className="section-kicker">ACCOUNT SETTINGS</span>
              <h2 id="account-settings-title">Keep your details up to date.</h2>
            </div>
            <div className="profile-settings-grid">
              <form className="profile-setting-card" onSubmit={submitUsername}>
                <h3>Screen name</h3>
                <p>Change how your name appears around BMovieDb.</p>
                <label htmlFor="profile-username">Username</label>
                <input id="profile-username" name="username" autoComplete="username" required minLength={3} maxLength={255}
                  value={username} onChange={(event) => setUsername(event.target.value)} />
                {feedback.username && <p role="status" className={`profile-feedback ${feedback.username.kind}`}>{feedback.username.text}</p>}
                <button type="submit" disabled={activeForm !== null}> {activeForm === "username" ? "Saving…" : "Save username"}</button>
              </form>

              <form className="profile-setting-card" onSubmit={submitEmail}>
                <h3>Email address</h3>
                <p>Your current password is required to change your email.</p>
                <label htmlFor="profile-email">New email address</label>
                <input id="profile-email" name="email" type="email" autoComplete="email" required maxLength={254}
                  value={email} onChange={(event) => setEmail(event.target.value)} />
                <label htmlFor="profile-email-password">Current password</label>
                <input id="profile-email-password" name="current-password" type="password" autoComplete="current-password"
                  required minLength={8} maxLength={255} value={emailPassword}
                  onChange={(event) => setEmailPassword(event.target.value)} />
                {feedback.email && <p role="status" className={`profile-feedback ${feedback.email.kind}`}>{feedback.email.text}</p>}
                <button type="submit" disabled={activeForm !== null}>{activeForm === "email" ? "Saving…" : "Change email"}</button>
              </form>

              <form className="profile-setting-card" onSubmit={submitPassword}>
                <h3>Password</h3>
                <p>Choose a password with at least eight characters.</p>
                <label htmlFor="profile-password-current">Current password</label>
                <input id="profile-password-current" type="password" autoComplete="current-password" required minLength={8} maxLength={255}
                  value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} />
                <label htmlFor="profile-password-new">New password</label>
                <input id="profile-password-new" type="password" autoComplete="new-password" required minLength={8} maxLength={255}
                  value={newPassword} onChange={(event) => setNewPassword(event.target.value)} />
                <label htmlFor="profile-password-confirm">Confirm new password</label>
                <input id="profile-password-confirm" type="password" autoComplete="new-password" required minLength={8} maxLength={255}
                  value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} />
                {feedback.password && <p role="status" className={`profile-feedback ${feedback.password.kind}`}>{feedback.password.text}</p>}
                <button type="submit" disabled={activeForm !== null}>{activeForm === "password" ? "Saving…" : "Change password"}</button>
              </form>
            </div>
          </section>

          <section className="profile-trust" aria-labelledby="profile-trust-title">
            <div className="profile-section-heading">
              <span className="section-kicker">YOUR CONTRIBUTIONS</span>
              <h2 id="profile-trust-title">Trust &amp; reputation.</h2>
            </div>
            <div className="profile-trust-summary">
              <div>
                <span className="profile-trust-level">{TRUST_LABELS[trustLevel] ?? trustLevel.replaceAll("_", " ")}</span>
                <strong>{score} <small>points</small></strong>
                <p>{trust?.can_submit_movies ? "You can submit movies for moderator review." : "Keep contributing to unlock movie submissions at 300 points."}</p>
              </div>
              {nextLevel && (
                <div className="profile-trust-progress">
                  <div className="profile-progress-label"><span>Next: {nextLevel.label}</span><span>{nextLevel.remaining} points to go</span></div>
                  <div className="profile-progress-track" role="progressbar" aria-label={`Progress to ${nextLevel.label}`}
                    aria-valuenow={nextLevel.progress} aria-valuemin={0} aria-valuemax={100}>
                    <span style={{ width: `${nextLevel.progress}%` }} />
                  </div>
                </div>
              )}
            </div>
            <h3 className="profile-history-title">Recent trust events</h3>
            {history.length ? (
              <ol className="profile-history-list">
                {history.slice(0, 10).map((event) => (
                  <li key={event.id}>
                    <span><strong>{EVENT_LABELS[event.event_type] ?? event.event_type.replaceAll("_", " ")}</strong><small>{formatDate(event.created_at)}</small></span>
                    <span className={event.points >= 0 ? "trust-positive" : "trust-negative"}>
                      {event.points > 0 ? "+" : ""}{event.points} pts
                    </span>
                  </li>
                ))}
              </ol>
            ) : <p className="profile-history-empty">No trust events to display yet.</p>}
          </section>
        </div>
      ) : (
        <section className="auth-page-card">
          <div className="auth-page-copy">
            <span className="section-kicker">{authMode === "login" ? "PULL UP A CHAIR" : "JOIN THE BACK ROW"}</span>
            <h2>{authMode === "login" ? "Welcome back." : "Make yourself at home."}</h2>
            <p>{authMode === "login" ? "Sign in to pick up where you left off." : "Save the strange ones. Rate the overlooked ones. Find your crowd."}</p>
          </div>
          <form className="auth-form profile-auth-form" onSubmit={submitAuth}>
            {authMode === "register" && <label>Screen name<input name="username" required minLength={3} maxLength={255} placeholder="What should we call you?" /></label>}
            <label>Email address<input name="email" type="email" required placeholder="you@example.com" /></label>
            <label>Password<input name="password" type="password" required minLength={8} placeholder="At least 8 characters" /></label>
            {error && <p className="inline-error" role="alert">{error}</p>}
            <button disabled={busy}>{busy ? "One moment…" : authMode === "login" ? "Sign in" : "Create account"} <span aria-hidden="true">→</span></button>
          </form>
          <p className="auth-page-switch">
            {authMode === "login" ? "New around here?" : "Already have an account?"}
            <button type="button" onClick={() => { setError(""); setAuthMode(authMode === "login" ? "register" : "login"); }}>
              {authMode === "login" ? "Create an account" : "Sign in"}
            </button>
          </p>
        </section>
      )}
    </main>
  );
}
