"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button, ErrorNote, Field, NoSpaceInput, PasswordInput } from "@/components/ui";
import { useAuth } from "@/lib/auth";

const schema = z.object({
  email: z.string().min(1, "Enter your email").email("That doesn't look like an email address"),
  password: z.string().min(1, "Enter your password"),
});
type Values = z.infer<typeof schema>;

function LoginForm() {
  const { user, login } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  // Only follow same-site relative redirects.
  const next = params.get("next");
  const safeNext = next && next.startsWith("/") && !next.startsWith("//") ? next : null;

  useEffect(() => {
    if (user) router.replace(safeNext ?? (user.role === "ADMIN" ? "/admin" : "/dashboard"));
  }, [user, router, safeNext]);

  const onSubmit = handleSubmit(async (v) => {
    setError(null);
    try {
      await login(v.email, v.password);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't sign you in");
    }
  });

  return (
    <>
      <h1 className="text-3xl">Sign in</h1>
      <p className="mt-2 text-ink-soft">Welcome back. Pick up where you left off.</p>
      <form onSubmit={onSubmit} className="mt-8 space-y-5" noValidate>
        {error && <ErrorNote message={error} />}
        <Field label="Email" error={errors.email?.message}>
          <NoSpaceInput type="text" inputMode="email" autoComplete="email" autoFocus {...register("email")} />
        </Field>
        <Field label="Password" error={errors.password?.message}>
          <PasswordInput autoComplete="current-password" {...register("password")} />
        </Field>
        <Button type="submit" variant="primary" className="w-full" loading={isSubmitting}>
          Sign in
        </Button>
      </form>
      <p className="mt-8 text-[14px] text-ink-soft">
        New here?{" "}
        <Link href="/register" className="text-ink underline underline-offset-4">
          Create an account
        </Link>
      </p>
      <div className="mt-10 border-t border-line pt-5 text-[13px] text-ink-soft">
        <p className="mb-1 font-medium text-ink">Demo accounts</p>
        <p className="num">customer@example.com / Customer123</p>
        <p className="num">admin@example.com / Admin123!</p>
      </div>
    </>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
