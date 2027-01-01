import { Eye, EyeOff, Lock, ShieldCheck } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getApiBaseUrl } from "../services/api";

export function LoginPage() {
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${getApiBaseUrl()}/api/v1/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        setError(body?.detail || body?.message || `Sign-in failed (HTTP ${res.status}).`);
        return;
      }
      nav("/");
    } catch {
      setError("Unable to reach authentication service.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F7F9FC] flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl p-6 sm:p-8 shadow-sm space-y-6">
        <div className="text-center space-y-1.5">
          <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-[#102A43] text-white mx-auto">
            <Lock className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="text-xl font-bold text-[#102A43]">BhoomiSetu AI Sign In</h1>
          <p className="text-xs text-slate-500">Intelligent Land Records & Acquisition Investigation Platform</p>
        </div>

        {error && (
          <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div>
            <label htmlFor="login-email" className="block text-xs font-medium text-slate-700 mb-1">
              Username or Email
            </label>
            <input
              id="login-email"
              type="text"
              required
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-[#102A43] focus:outline-none"
              placeholder="Enter your username or email"
            />
          </div>
          <div>
            <label htmlFor="login-password" className="block text-xs font-medium text-slate-700 mb-1">
              Password
            </label>
            <div className="relative">
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                required
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-md border border-slate-300 px-3 py-2 pr-10 text-sm focus:border-[#102A43] focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-500 hover:text-[#102A43]"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>
          <button
            type="submit"
            disabled={busy}
            className="w-full py-2.5 rounded-md bg-[#102A43] text-white text-sm font-semibold hover:bg-[#0B1F33] disabled:opacity-60"
          >
            {busy ? "Signing in..." : "Sign In Securely"}
          </button>
        </form>

        <div className="pt-2 border-t border-slate-100 text-[11px] text-slate-500 space-y-1">
          <div className="flex items-center gap-1.5 text-[#087F5B] font-medium">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Public sign-up is disabled. Accounts are provisioned by an administrator.
          </div>
          <div>
            <Link to="/landing" className="underline text-[#102A43]">
              Return to platform overview
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
