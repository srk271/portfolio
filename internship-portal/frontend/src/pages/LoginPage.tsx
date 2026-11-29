import { Lock, Radar } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useNavigate, useSearchParams } from "react-router";
import { isApiError } from "@/api/client";
import { useAuthStatus, useLogin } from "@/api/hooks/useAuth";
import { errorMessage } from "@/lib/errors";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Input";

function safeNext(next: string | null): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/login")) return "/";
  return next;
}

export default function LoginPage() {
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const navigate = useNavigate();
  const auth = useAuthStatus();
  const login = useLogin();
  const [password, setPassword] = useState("");

  useEffect(() => {
    document.title = "Sign in · Internship Research Portal";
  }, []);

  if (auth.data && (!auth.data.auth_enabled || auth.data.authenticated)) return <Navigate to={next} replace />;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    login.mutate({ password }, { onSuccess: () => navigate(next, { replace: true }) });
  };

  const message = login.isError
    ? isApiError(login.error) && login.error.code === "invalid_credentials"
      ? "Incorrect password. Try again."
      : errorMessage(login.error)
    : null;

  return (
    <main className="flex min-h-dvh items-center justify-center px-4 py-12">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center text-center">
          <span className="flex size-11 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm dark:bg-indigo-500">
            <Radar className="size-5" aria-hidden="true" />
          </span>
          <h1 className="mt-4 text-xl font-semibold text-zinc-900 dark:text-zinc-50">Internship Research Portal</h1>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">This portal is password protected.</p>
        </div>
        <form onSubmit={submit} className="space-y-4 rounded-xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
          <Field label="Password" error={message}>
            {({ id, describedBy }) => (
              <Input
                id={id}
                type="password"
                autoComplete="current-password"
                autoFocus
                required
                aria-describedby={describedBy}
                aria-invalid={message ? true : undefined}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            )}
          </Field>
          <Button type="submit" variant="primary" className="w-full" loading={login.isPending} icon={<Lock className="size-4" aria-hidden="true" />}>
            Sign in
          </Button>
        </form>
      </div>
    </main>
  );
}
