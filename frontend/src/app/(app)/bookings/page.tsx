"use client";

import { useState } from "react";
import Link from "next/link";
import { BookingDialog } from "@/components/BookingDialog";
import { Empty, ErrorNote, Loading, PageHeader, Pager, StatusMark } from "@/components/ui";
import { qs } from "@/lib/api";
import { formatClock, formatMoney } from "@/lib/format";
import { useApi, useClampPage } from "@/lib/useApi";
import type { Booking, BookingStatus, Page } from "@/lib/types";

const TABS: { value: "" | BookingStatus; label: string }[] = [
  { value: "", label: "All" },
  { value: "PENDING", label: "Pending" },
  { value: "CONFIRMED", label: "Confirmed" },
  { value: "IN_PROGRESS", label: "In progress" },
  { value: "COMPLETED", label: "Completed" },
  { value: "CANCELLED", label: "Cancelled" },
];

export function DateStub({ iso }: { iso: string }) {
  const d = new Date(iso);
  return (
    <div className="w-14 shrink-0 border border-line-strong bg-sheet py-1.5 text-center leading-none">
      <div className="text-[11px] text-ink-soft">{new Intl.DateTimeFormat("en-GB", { month: "short" }).format(d)}</div>
      <div className="num my-1 font-serif text-2xl">{d.getDate()}</div>
      <div className="text-[11px] text-ink-soft">{new Intl.DateTimeFormat("en-GB", { weekday: "short" }).format(d)}</div>
    </div>
  );
}

export default function MyBookings() {
  const [status, setStatus] = useState<"" | BookingStatus>("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<Booking | null>(null);
  const { data, error, loading, reload } = useApi<Page<Booking>>(`/bookings${qs({ status, page, size: 8 })}`);
  useClampPage(data, setPage);

  return (
    <>
      <PageHeader title="My bookings" intro="Everything you've booked, newest visits first." />
      <div className="mb-6 flex flex-wrap gap-x-6 gap-y-1 text-[14px]" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.value}
            role="tab"
            aria-selected={status === t.value}
            onClick={() => (setStatus(t.value), setPage(1))}
            className={`border-b-2 py-1.5 ${status === t.value ? "border-brick text-ink" : "border-transparent text-ink-soft hover:text-ink"}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {error ? (
        <ErrorNote message={error.message} onRetry={reload} />
      ) : loading && !data ? (
        <Loading />
      ) : data && data.total === 0 ? (
        <Empty
          title={status ? "No bookings with that status" : "Nothing booked yet"}
          action={<Link href="/services" className="rounded-sm bg-brick px-4 py-2.5 font-medium text-sheet hover:bg-brick-dark">Browse services</Link>}
        >
          {status ? "Try another tab." : "When you book a service it will show up here, and you can follow it from pending to done."}
        </Empty>
      ) : (
        data && (
          <>
            <ul className={`border-t border-line ${loading ? "opacity-60" : ""}`}>
              {data.items.map((b) => (
                <li key={b.id} className="border-b border-line">
                  <button onClick={() => setOpen(b)} className="flex w-full items-center gap-5 py-4 text-left hover:bg-sheet/70">
                    <DateStub iso={b.scheduled_at} />
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-serif text-xl">{b.service.name}</p>
                      <p className="truncate text-[13px] text-ink-soft">
                        {formatClock(b.scheduled_at)} · {b.address}
                      </p>
                    </div>
                    <div className="hidden text-right sm:block">
                      <StatusMark status={b.status} />
                      <p className="num mt-0.5 text-[13px] text-ink-soft">{formatMoney(b.total_price)}</p>
                    </div>
                  </button>
                  <div className="-mt-2 pb-3 pl-[4.75rem] sm:hidden"><StatusMark status={b.status} /></div>
                </li>
              ))}
            </ul>
            <Pager page={data.page} pages={data.pages} total={data.total} size={data.size} onChange={setPage} />
          </>
        )
      )}
      <BookingDialog booking={open} mode="customer" onClose={() => setOpen(null)} onChanged={reload} />
    </>
  );
}
