"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { ErrorNote, Figure, Loading, StatusMark } from "@/components/ui";
import { ServiceRow } from "@/components/ServiceRow";
import { useAuth } from "@/lib/auth";
import { formatDateTime, formatMoney, greeting } from "@/lib/format";
import { useApi } from "@/lib/useApi";
import type { BookingSummary, Page, Service } from "@/lib/types";

export default function Dashboard() {
  const { user } = useAuth();
  // Counts come from the API (computed in SQL), so they stay right however many bookings exist.
  const summary = useApi<BookingSummary>("/bookings/summary");
  const services = useApi<Page<Service>>("/services?size=4&sort=price&order=asc");
  const next = summary.data?.next ?? null;

  return (
    <>
      <header className="mb-10">
        <p className="text-ink-soft">{greeting()},</p>
        <h1 className="text-4xl sm:text-5xl">{user?.full_name.split(" ")[0]}.</h1>
      </header>

      {summary.error ? (
        <ErrorNote message={summary.error.message} onRetry={summary.reload} />
      ) : !summary.data ? (
        <Loading />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-6 sm:grid-cols-3">
            <Figure value={summary.data.upcoming} label="coming up" tone="var(--color-brick)" />
            <Figure value={summary.data.by_status.PENDING} label="awaiting confirmation" tone="var(--color-ochre)" />
            <Figure value={summary.data.by_status.COMPLETED} label="jobs completed" tone="var(--color-moss)" />
          </div>

          <section className="mt-12">
            <h2 className="mb-4 text-2xl">Your next visit</h2>
            {next ? (
              <div className="flex flex-wrap items-center justify-between gap-4 border border-line-strong bg-sheet p-6">
                <div>
                  <p className="font-serif text-2xl">{next.service.name}</p>
                  <p className="mt-1 text-ink-soft">{formatDateTime(next.scheduled_at)} · {next.address}</p>
                  <div className="mt-2"><StatusMark status={next.status} /></div>
                </div>
                <div className="text-right">
                  <p className="num font-serif text-2xl">{formatMoney(next.total_price)}</p>
                  <Link href="/bookings" className="mt-1 inline-flex items-center gap-1 text-[14px] underline underline-offset-4">
                    Manage <ArrowRight size={14} />
                  </Link>
                </div>
              </div>
            ) : (
              <div className="border border-dashed border-line-strong p-6 text-ink-soft">
                Nothing scheduled.{" "}
                <Link href="/services" className="text-ink underline underline-offset-4">Book something</Link>, and it&apos;ll show up here.
              </div>
            )}
          </section>
        </>
      )}

      <section className="mt-14">
        <div className="mb-2 flex items-baseline justify-between">
          <h2 className="text-2xl">Good places to start</h2>
          <Link href="/services" className="text-[14px] underline underline-offset-4">All services</Link>
        </div>
        {services.data ? <ul>{services.data.items.map((s) => <ServiceRow key={s.id} service={s} />)}</ul> : !services.error && <Loading />}
      </section>
    </>
  );
}
