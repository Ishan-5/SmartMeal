"use client";

import { CheckCircle2, ChevronDown, Download, LoaderCircle, LogOut, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { initialiseName } from "@/lib/utils";

interface SessionUser {
  name: string;
  email: string;
}

export function AccountMenu({ user }: { user: SessionUser }) {
  const [open, setOpen] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState<"export" | "logout" | "delete" | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setConfirmingDelete(false);
      setOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  function openDelete() {
    setError("");
    setNotice("");
    setPassword("");
    setConfirmingDelete(true);
  }

  async function exportData() {
    setBusy("export");
    setError("");
    setNotice("");
    try {
      const response = await fetch("/api/account/export");
      if (!response.ok) {
        const data = (await response.json().catch(() => ({}))) as { error?: string };
        throw new Error(data.error ?? "Could not export your data.");
      }
      const blob = await response.blob();
      const disposition = response.headers.get("content-disposition") ?? "";
      const filename = disposition.match(/filename="([^"]+)"/)?.[1] ?? "smartmeal-account.json";
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setNotice("Your data is downloading.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not export your data.");
    } finally {
      setBusy(null);
    }
  }

  async function logOut() {
    setBusy("logout");
    setError("");
    try {
      const response = await fetch("/api/auth/logout", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      if (!response.ok) throw new Error("Could not log out right now.");
      window.location.assign("/");
    } catch (cause) {
      setBusy(null);
      setError(cause instanceof Error ? cause.message : "Could not log out right now.");
    }
  }

  async function deleteAccount(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!password) {
      setError("Enter your password to confirm.");
      return;
    }
    setBusy("delete");
    setError("");
    try {
      const response = await fetch("/api/account/delete", {
        method: "DELETE",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirm: true, password }),
      });
      const data = (await response.json().catch(() => ({}))) as { error?: string };
      if (!response.ok) throw new Error(data.error ?? "Could not delete your account.");
      window.location.assign("/");
    } catch (cause) {
      setBusy(null);
      setError(cause instanceof Error ? cause.message : "Could not delete your account.");
    }
  }

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        onClick={() => {
          setOpen((current) => !current);
          setNotice("");
          setError("");
        }}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Account menu for ${user.name}`}
        className="flex items-center gap-1.5 rounded-full"
      >
        <span className="grid h-9 w-9 place-items-center rounded-full bg-mint text-xs font-bold text-moss ring-1 ring-moss/15">
          {initialiseName(user.name)}
        </span>
        <ChevronDown className="hidden h-3.5 w-3.5 text-muted sm:block" />
      </button>

      {open && (
        <div
          role="menu"
          aria-label="Account"
          className="absolute right-0 top-12 z-[85] w-64 overflow-hidden rounded-2xl border border-moss/10 bg-paper shadow-soft"
        >
          <div className="border-b border-moss/10 px-4 py-3">
            <p className="truncate text-sm font-semibold text-ink">{user.name}</p>
            <p className="truncate text-[11px] text-muted">{user.email}</p>
          </div>

          {notice && (
            <p className="flex items-center gap-1.5 px-4 pt-3 text-[11px] text-moss">
              <CheckCircle2 className="h-3.5 w-3.5" /> {notice}
            </p>
          )}
          {error && !confirmingDelete && (
            <p className="px-4 pt-3 text-[11px] text-clay" role="alert">
              {error}
            </p>
          )}

          <div className="p-1.5">
            <button
              type="button"
              role="menuitem"
              onClick={() => void exportData()}
              disabled={busy !== null}
              className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm text-ink hover:bg-cream disabled:opacity-50"
            >
              {busy === "export" ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              Export my data
            </button>
            <button
              type="button"
              role="menuitem"
              onClick={() => void logOut()}
              disabled={busy !== null}
              className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm text-ink hover:bg-cream disabled:opacity-50"
            >
              {busy === "logout" ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <LogOut className="h-4 w-4" />}
              Log out
            </button>
            <button
              type="button"
              role="menuitem"
              onClick={openDelete}
              disabled={busy !== null}
              className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm text-clay hover:bg-clay/10 disabled:opacity-50"
            >
              <Trash2 className="h-4 w-4" /> Delete account
            </button>
          </div>
        </div>
      )}

      {confirmingDelete && (
        <div
          className="fixed inset-0 z-[90] flex items-end justify-center bg-ink/40 p-0 backdrop-blur-sm sm:items-center sm:p-6"
          role="presentation"
          onClick={() => setConfirmingDelete(false)}
        >
          <form
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-account-title"
            onClick={(event) => event.stopPropagation()}
            onSubmit={deleteAccount}
            className="w-full max-w-sm rounded-t-4xl border border-moss/10 bg-paper p-6 shadow-soft sm:rounded-4xl"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="field-label">Your account</p>
                <h2 id="delete-account-title" className="font-serif text-xl text-ink">Delete account</h2>
              </div>
              <button
                type="button"
                onClick={() => setConfirmingDelete(false)}
                className="grid h-9 w-9 place-items-center rounded-full bg-cream text-muted hover:text-moss"
                aria-label="Cancel account deletion"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-3 text-xs leading-relaxed text-muted">
              This removes your account, saved plans and sessions for good. Your plans cannot be recovered.
            </p>
            <label htmlFor="delete-password" className="field-label mt-5 block">Password</label>
            <input
              id="delete-password"
              type="password"
              autoFocus
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              className="input mt-1.5"
            />
            {error && <p className="mt-3 text-xs text-clay" role="alert">{error}</p>}
            <div className="mt-5 flex gap-2">
              <button
                type="button"
                onClick={() => setConfirmingDelete(false)}
                className="btn-outline flex-1 justify-center"
              >
                Keep my account
              </button>
              <button
                type="submit"
                disabled={busy === "delete"}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-clay px-4 py-2.5 text-sm font-semibold text-paper disabled:opacity-60"
              >
                {busy === "delete" && <LoaderCircle className="h-4 w-4 animate-spin" />}
                Delete forever
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
