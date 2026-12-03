"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button, ErrorNote, Field, Input, NoSpaceInput, PasswordInput } from "@/components/ui";
import { applyFieldErrors } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const schema = z.object({
  full_name: z.string().trim().min(2, "Tell us your name (at least 2 characters)").max(120),
  email: z.string().min(1, "Enter your email").email("That doesn't look like an email address"),
  password: z
    .string()
    .min(8, "Use at least 8 characters")
    .max(64, "Use 64 characters or fewer")
    .regex(/[A-Za-z]/, "Include at least one letter")
    .regex(/\d/, "Include at least one number"),
});
type Values = z.infer<typeof schema>;

export default function RegisterPage() {
  const { user, register: signUp } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError: setFieldError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  useEffect(() => {
    if (user) router.replace(user.role === "ADMIN" ? "/admin" : "/dashboard");
  }, [user, router]);

  const onSubmit = handleSubmit(async (v) => {
    setError(null);
    try {
      await signUp(v);
    } catch (e) {
      if (!applyFieldErrors(e, setFieldError as never)) setError(e instanceof Error ? e.message : "Couldn't create your account");
    }
  });

  return (
    <>
      <h1 className="text-3xl">Create your account</h1>
      <p className="mt-2 text-ink-soft">It takes a minute, and you can book straight away.</p>
      <form onSubmit={onSubmit} className="mt-8 space-y-5" noValidate>
        {error && <ErrorNote message={error} />}
        <Field label="Full name" error={errors.full_name?.message}>
          <Input autoComplete="name" autoFocus {...register("full_name")} />
        </Field>
        <Field label="Email" error={errors.email?.message}>
          <NoSpaceInput type="text" inputMode="email" autoComplete="email" {...register("email")} />
        </Field>
        <Field label="Password" error={errors.password?.message} hint="8 to 64 characters, with a letter and a number. No spaces.">
          <PasswordInput autoComplete="new-password" {...register("password")} />
        </Field>
        <Button type="submit" variant="primary" className="w-full" loading={isSubmitting}>
          Create account
        </Button>
      </form>
      <p className="mt-8 text-[14px] text-ink-soft">
        Already have an account?{" "}
        <Link href="/login" className="text-ink underline underline-offset-4">
          Sign in
        </Link>
      </p>
    </>
  );
}
