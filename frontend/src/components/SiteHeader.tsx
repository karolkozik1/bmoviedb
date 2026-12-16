"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ApiRequestError, apiRequest, User } from "@/lib/api";

function SearchIcon() {
  return (
    <svg
      width="17"
      height="17"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-4-4" />
    </svg>
  );
}

export default function SiteHeader() {
  const pathname = usePathname();
  const router = useRouter();
  const menuRef = useRef<HTMLDivElement>(null);
  const [user, setUser] = useState<User | null>(null);
  const [hasToken, setHasToken] = useState(false);
  const [menuPath, setMenuPath] = useState<string | null>(null);
  const [accountError, setAccountError] = useState("");
  const menuOpen = menuPath === pathname;

  const syncAccount = useCallback(async () => {
    const token = window.localStorage.getItem("bmoviedb_token");
    setHasToken(Boolean(token));
    if (!token) {
      setUser(null);
      setAccountError("");
      return;
    }

    try {
      const currentUser = await apiRequest<User>("/users/me", { token });
      setUser(currentUser);
      setAccountError("");
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 401) {
        window.localStorage.removeItem("bmoviedb_token");
        setHasToken(false);
        setUser(null);
        setAccountError("");
        return;
      }
      setAccountError("Your account details could not be loaded.");
    }
  }, []);

  useEffect(() => {
    void Promise.resolve().then(syncAccount);
    window.addEventListener("storage", syncAccount);
    window.addEventListener("bmoviedb:auth-changed", syncAccount);
    return () => {
      window.removeEventListener("storage", syncAccount);
      window.removeEventListener("bmoviedb:auth-changed", syncAccount);
    };
  }, [syncAccount]);

  useEffect(() => {
    if (!menuOpen) return;
    function dismissMenu(event: MouseEvent | KeyboardEvent) {
      if (event instanceof KeyboardEvent && event.key === "Escape") {
        setMenuPath(null);
      } else if (
        event instanceof MouseEvent &&
        !menuRef.current?.contains(event.target as Node)
      ) {
        setMenuPath(null);
      }
    }
    document.addEventListener("mousedown", dismissMenu);
    document.addEventListener("keydown", dismissMenu);
    return () => {
      document.removeEventListener("mousedown", dismissMenu);
      document.removeEventListener("keydown", dismissMenu);
    };
  }, [menuOpen]);

  function signOut() {
    window.localStorage.removeItem("bmoviedb_token");
    window.dispatchEvent(new Event("bmoviedb:auth-changed"));
    setMenuPath(null);
    router.push("/discover");
  }

  return (
    <header className="topbar">
      <Link className="brand" href="/discover" aria-label="BMovieDb home">
        <span className="brand-mark"><span /></span>
        <span>bmovie<span className="brand-light">db</span></span>
      </Link>
      <nav className="main-nav" aria-label="Main navigation">
        <Link className={pathname === "/discover" ? "nav-active" : ""} href="/discover">Discover</Link>
        <Link className={pathname === "/search" ? "nav-active" : ""} href="/search">Search</Link>
      </nav>
      <form className="search" action="/search" method="get">
        <SearchIcon />
        <input aria-label="Search movies" name="q" placeholder="Search movies..." />
        <kbd>↵</kbd>
      </form>
      <div className="account-area" ref={menuRef}>
        {hasToken ? (
          <div className="user-menu">
            <button
              className={`user-menu-trigger ${pathname.startsWith("/profile") ? "profile-active" : ""}`}
              type="button"
              aria-expanded={menuOpen}
              aria-haspopup="menu"
              onClick={() => setMenuPath((openPath) => openPath === pathname ? null : pathname)}
            >
              <span className="user-menu-avatar" aria-hidden="true">
                <svg viewBox="0 0 32 32" fill="none">
                  <circle cx="16" cy="16" r="15" fill="#566477" />
                  <path d="M16 4.8a5.2 5.2 0 0 0-5.2 5.2v3.2a5.2 5.2 0 0 0 10.4 0V10A5.2 5.2 0 0 0 16 4.8Z" fill="#9BA9BA" />
                  <path d="M5.2 26.1a11.9 11.9 0 0 1 21.6 0A14.9 14.9 0 0 1 16 31 14.9 14.9 0 0 1 5.2 26.1Z" fill="#9BA9BA" />
                </svg>
              </span>
              <span className="user-menu-name">{user?.username ?? "Profile"}</span>
              <svg className="user-menu-chevron" width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                <path d="m4 6 4 4 4-4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
            {menuOpen && (
              <div className="user-menu-dropdown" role="menu">
                {accountError && <p className="user-menu-error" role="status">{accountError}</p>}
                <Link href="/profile" role="menuitem" onClick={() => setMenuPath(null)}>Your profile</Link>
                <Link href="/profile/watchlist" role="menuitem" onClick={() => setMenuPath(null)}>Your watchlist</Link>
                {(user?.role === "moderator" || user?.role === "admin") && (
                  <Link href="/moderation" role="menuitem" onClick={() => setMenuPath(null)}>Moderation</Link>
                )}
                {user?.role === "admin" && (
                  <Link href="/admin" role="menuitem" onClick={() => setMenuPath(null)}>Administration</Link>
                )}
                <button type="button" role="menuitem" onClick={signOut}>Sign out</button>
              </div>
            )}
          </div>
        ) : (
          <Link className={`guest-profile-link ${pathname.startsWith("/profile") ? "profile-active" : ""}`} href="/profile">
            Sign in
          </Link>
        )}
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="footer">
      <Link className="brand" href="/discover">
        <span className="brand-mark"><span /></span>
        <span>bmovie<span className="brand-light">db</span></span>
      </Link>
      <span>Good films. Strange corners. No dress code.</span>
      <span>For the beautifully offbeat <b>✳</b></span>
    </footer>
  );
}
