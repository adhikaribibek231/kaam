"use client";

import Link from "next/link";
import { Brand } from "@/components/Nav";
import { useAuth } from "@/lib/auth";

const ratecard = [
  ["Standard home cleaning", "1½ h"],
  ["Plumbing repair", "1 h"],
  ["AC servicing", "1 h"],
  ["Interior painting, per room", "5 h"],
  ["Pest control treatment", "1½ h"],
];

const steps = [
  ["Choose a service", "Browse what's on offer, with the price and time shown upfront."],
  ["Pick a slot", "See which times are still free and book the one that works for you."],
  ["We confirm, you relax", "You'll see your booking move from pending to confirmed to done."],
];

export default function Home() {
  const { user } = useAuth();
  const dest = user ? (user.role === "ADMIN" ? "/admin" : "/dashboard") : "/login";

  return (
    <div className="mx-auto max-w-5xl px-5">
      <header className="flex items-center justify-between py-6">
        <Brand />
        <div className="flex items-center gap-5 text-[14px]">
          {user ? (
            <Link href={dest} className="underline underline-offset-4">
              Go to your account
            </Link>
          ) : (
            <>
              <Link href="/login" className="text-ink-soft hover:text-ink">
                Sign in
              </Link>
              <Link href="/register" className="rounded-sm bg-ink px-4 py-2 font-medium text-sheet hover:bg-black">
                Create account
              </Link>
            </>
          )}
        </div>
      </header>

      <section className="grid items-center gap-12 py-16 md:grid-cols-[1.15fr_1fr] md:py-24">
        <div>
          <h1 className="text-5xl leading-[1.05] sm:text-6xl">
            Home help,
            <br />
            booked in <em className="text-brick not-italic">two minutes</em>.
          </h1>
          <p className="mt-6 max-w-md text-lg text-ink-soft">
            Cleaners, plumbers, electricians and more. Choose a time, we send someone reliable, you get on with your day.
          </p>
          <Link
            href={user ? "/services" : "/register"}
            className="mt-8 inline-block rounded-sm bg-brick px-6 py-3 font-medium text-sheet hover:bg-brick-dark"
          >
            {user ? "Browse services" : "Get started"}
          </Link>
        </div>

        <div className="rotate-[0.6deg] border border-line-strong bg-sheet p-6 shadow-[6px_6px_0_0_var(--color-line)]">
          <p className="font-serif text-lg">A few of the things we do</p>
          <ul className="mt-4">
            {ratecard.map(([name, time]) => (
              <li key={name} className="flex items-baseline gap-2 py-1.5">
                <span>{name}</span>
                <span className="flex-1 translate-y-[-3px] border-b border-dotted border-line-strong" />
                <span className="num text-[13px] text-ink-soft">{time}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="grid gap-10 border-t border-line py-14 md:grid-cols-3">
        {steps.map(([title, body], i) => (
          <div key={title}>
            <span className="num font-serif text-4xl text-line-strong">{i + 1}</span>
            <h2 className="mt-2 text-xl">{title}</h2>
            <p className="mt-2 text-ink-soft">{body}</p>
          </div>
        ))}
      </section>

      <footer className="border-t border-line py-8 text-[13px] text-ink-soft">Kaam · a demo booking system</footer>
    </div>
  );
}
