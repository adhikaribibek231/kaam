"use client";

import { useState } from "react";
import Link from "next/link";
import { BookingDialog } from "@/components/BookingDialog";
import { ErrorNote, Figure, Loading, PageHeader } from "@/components/ui";
import { formatDateTime, formatMoney, STATUS_COLOR, STATUS_SHORT } from "@/lib/format";
import { useApi } from "@/lib/useApi";
import type { Booking, BookingStatus, DashboardStats, Page } from "@/lib/types";

const ORDER: BookingStatus[] = ["PENDING", "CONFIRMED", "IN_PROGRESS", "COMPLETED", "CANCELLED"];

export default function AdminHome() {
  const stats = useApi<DashboardStats>("/admin/stats");
  const pending = useApi<Page<Booking>>("/admin/bookings?status=PENDING&sort=scheduled_at&order=asc&size=6");
  const [open, setOpen] = useState<Booking | null>(null);

  const refresh = () => (stats.reload(), pending.reload());

  return (
    <>
      <PageHeader title="Overview" intro="What needs attention today, and how the business is doing." />
      {stats.error ? (
        <ErrorNote message={stats.error.message} onRetry={stats.reload} />
      ) : !stats.data ? (
        <Loading />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-6 md:grid-cols-4">
            <Figure value={stats.data.by_status.PENDING} label="waiting for a decision" tone="var(--color-ochre)" />
            <Figure value={stats.data.upcoming_bookings} label="upcoming visits" tone="var(--color-brick)" />
            <Figure value={formatMoney(stats.data.revenue)} label="earned from completed jobs" tone="var(--color-moss)" />
            <Figure value={stats.data.total_customers} label="customers" />
          </div>

          <section className="mt-12">
            <h2 className="mb-3 text-2xl">All {stats.data.total_bookings} bookings by status</h2>
            {stats.data.total_bookings > 0 && (
              <>
                <div className="flex h-3 overflow-hidden rounded-sm" role="img" aria-label="Booking status breakdown">
                  {ORDER.map((s) => (
                    <div key={s} style={{ flex: stats.data!.by_status[s], background: STATUS_COLOR[s] }} title={`${STATUS_SHORT[s]}: ${stats.data!.by_status[s]}`} />
                  ))}
                </div>
                <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-[13px]">
                  {ORDER.map((s) => (
                    <li key={s} className="flex items-center gap-1.5">
                      <span className="h-2 w-2 rounded-full" style={{ background: STATUS_COLOR[s] }} />
                      {STATUS_SHORT[s]} <span className="num text-ink-soft">{stats.data!.by_status[s]}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </section>
        </>
      )}

      <section className="mt-12">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 className="text-2xl">Waiting for a decision</h2>
          <Link href="/admin/bookings?status=PENDING" className="text-[14px] underline underline-offset-4">See all</Link>
        </div>
        {pending.error ? (
          <ErrorNote message={pending.error.message} onRetry={pending.reload} />
        ) : !pending.data ? (
          <Loading />
        ) : pending.data.items.length === 0 ? (
          <p className="border border-dashed border-line-strong p-6 text-ink-soft">You&apos;re all caught up: no pending bookings.</p>
        ) : (
          <ul className="border-t border-line">
            {pending.data.items.map((b) => (
              <li key={b.id} className="border-b border-line">
                <button onClick={() => setOpen(b)} className="flex w-full flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3.5 text-left hover:bg-sheet/70">
                  <span>
                    <span className="font-serif text-lg">{b.service.name}</span>
                    <span className="ml-3 text-ink-soft">{b.user.full_name}</span>
                  </span>
                  <span className="num text-[14px] text-ink-soft">{formatDateTime(b.scheduled_at)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
      <BookingDialog booking={open} mode="admin" onClose={() => setOpen(null)} onChanged={refresh} />
    </>
  );
}
