"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import StaffGate from "@/components/StaffGate";
import { apiRequest, ApiRequestError } from "@/lib/api";
import "../moderation/staff.css";

type Role = "user" | "moderator" | "admin";
type AdminUser = { id: number; username: string; email: string; role: Role; trust_score: number; is_active: boolean };
const PAGE_SIZE = 30;

function AdminDashboard({ token, currentUserId }: { token: string; currentUserId: number }) {
    const [users, setUsers] = useState<AdminUser[]>([]);
    const [offset, setOffset] = useState(0);
    const [refreshKey, setRefreshKey] = useState(0);
    const [selected, setSelected] = useState<Record<number, Role>>({});
    const [loading, setLoading] = useState(true);
    const [busyId, setBusyId] = useState<number | null>(null);
    const [error, setError] = useState("");
    const [message, setMessage] = useState("");

    useEffect(() => {
        let isCurrentRequest = true;
        apiRequest<AdminUser[]>(`/admin/users?skip=${offset}&limit=${PAGE_SIZE}`, { token })
            .then((data) => {
                if (!isCurrentRequest) return;
                setUsers(data);
                setError("");
            })
            .catch((err: unknown) => {
                if (isCurrentRequest) setError(err instanceof Error ? err.message : "Unable to fetch users.");
            })
            .finally(() => {
                if (isCurrentRequest) setLoading(false);
            });

        return () => {
            isCurrentRequest = false;
        };
    }, [offset, refreshKey, token]);

    async function saveRole(user: AdminUser) {
        const newRole = selected[user.id] ?? user.role;
        if (newRole === user.role || user.id === currentUserId) return;
        if (!window.confirm(`Change ${user.username}'s role from ${user.role} to ${newRole}?`)) return;
        setBusyId(user.id);
        setError("");
        setMessage("");
        try {
            const updated = await apiRequest<AdminUser>(`/admin/users/${user.id}/role`, {
                method: "PATCH", token, body: JSON.stringify({ role: newRole })
            });
            setUsers((prev) => prev.map((entry) => entry.id === updated.id ? updated : entry));
            setSelected((prev) => ({ ...prev, [user.id]: updated.role }));
            setMessage(`Role updated for ${updated.username}.`);
        } catch (err) {
            if (err instanceof ApiRequestError && err.status === 403) setError("Operation forbidden (for example: cannot demote the last administrator).");
            else setError(err instanceof Error ? err.message : "Unable to change role.");
        } finally {
            setBusyId(null);
        }
    }

    return (
        <main className="staff-page">
            <div className="staff-heading">
                <span className="section-kicker">BMOVIEDB • ADMIN</span>
                <h1>User administration</h1>
                <p>Assign roles and review account status. Role changes are verified by the backend.</p>
            </div>
            <nav className="staff-links" aria-label="Staff navigation">
                <Link href="/profile">Profile</Link>
                <Link href="/moderation">Moderation</Link>
            </nav>
            <section className="staff-panel">
                <div className="staff-toolbar">
                    <h2>Accounts</h2>
                    <button
                        type="button"
                        disabled={busyId !== null || loading}
                        onClick={() => {
                            setLoading(true);
                            setRefreshKey((current) => current + 1);
                        }}
                    >
                        Refresh
                    </button>
                </div>
                {error && <p className="staff-error" role="alert">{error}</p>}
                {message && <p className="staff-success" role="status">{message}</p>}
                {loading ? <p role="status">Loading users…</p> : (
                    <div className="staff-user-list">
                        {users.map((user) => (
                            <div className="staff-user" key={user.id}>
                                <div>
                                    <strong>{user.username}</strong> {user.id === currentUserId && <small>(you)</small>}
                                    <span>{user.email}</span>
                                    <small>#{user.id} · {user.trust_score} trust points · {user.is_active ? "Active" : "Inactive"}</small>
                                </div>
                                <div className="staff-role-actions">
                                    <label htmlFor={`role-${user.id}`}>Role</label>
                                    <select
                                        id={`role-${user.id}`}
                                        value={selected[user.id] ?? user.role}
                                        disabled={user.id === currentUserId || busyId !== null}
                                        onChange={(event) => setSelected((prev) => ({ ...prev, [user.id]: event.target.value as Role }))}
                                    >
                                        <option value="user">User</option>
                                        <option value="moderator">Moderator</option>
                                        <option value="admin">Admin</option>
                                    </select>
                                    <button
                                        type="button"
                                        disabled={user.id === currentUserId || busyId !== null || (selected[user.id] ?? user.role) === user.role}
                                        onClick={() => void saveRole(user)}
                                    >
                                        {busyId === user.id ? "Saving…" : "Save"}
                                    </button>
                                </div>
                            </div>
                        ))}
                        {!users.length && <p>No users in this page.</p>}
                    </div>
                )}
                <div className="staff-pagination">
                    <button
                        type="button"
                        disabled={offset === 0 || busyId !== null}
                        onClick={() => {
                            setLoading(true);
                            setOffset((current) => Math.max(0, current - PAGE_SIZE));
                        }}
                    >
                        Previous
                    </button>
                    <span>Page {Math.floor(offset / PAGE_SIZE) + 1}</span>
                    <button
                        type="button"
                        disabled={users.length < PAGE_SIZE || busyId !== null}
                        onClick={() => {
                            setLoading(true);
                            setOffset((current) => current + PAGE_SIZE);
                        }}
                    >
                        Next
                    </button>
                </div>
            </section>
        </main>
    );
}

export default function AdminPage() {
    return <StaffGate adminOnly>{({ token, user }) => <AdminDashboard token={token} currentUserId={user.id} />}</StaffGate>;
}