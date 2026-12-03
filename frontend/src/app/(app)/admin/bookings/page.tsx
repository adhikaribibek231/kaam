"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { BookingDialog } from "@/components/BookingDialog";
import { Empty, ErrorNote, Input, Loading, PageHeader, Pager, Select, StatusMark } from "@/components/ui";
import { qs } from "@/lib/api";
import { formatDateTime, formatMoney, STATUS_SHORT } from "@/lib/format";
import { useApi, useClampPage } from "@/lib/useApi";
import type { Booking, BookingStatus, Page } from "@/lib/types";

const STATUSES = Object.keys(STATUS_SHORT) as BookingStatus[];
const localDay = (v: string, plusDays = 0) => {
  const [y, m, d] = v.split("-").map(Number);
  return new Date(y, m - 1, d + plusDays).toISOString();
};

function Bookings() {
  const initial = useSearchParams().get("status") as BookingStatus | null;
  const [status, setStatus] = useState<string>(initial && STATUSES.includes(initial) ? initial : "");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState("scheduled_at:desc");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<Booking | null>(null);

  useEffect(() => {
    const t = setTimeout(() => (setQ(search), setPage(1)), 300);
    return () => clearTimeout(t);
  }, [search]);

  const [sortBy, order] = sort.split(":");
  const { data, error, loading, reload } = useApi<Page<Booking>>(
    `/admin/bookings${qs({
      status,
      q,
      date_from: from ? localDay(from) : "",
      date_to: to ? localDay(to, 1) : "", // inclusive end date
      sort: sortBy,
      order,
      page,
      size: 10,
    })}`,
  );
  useClampPage(data, setPage);
  const reset = <T,>(set: (v: T) => void) => (v: T) => (set(v), setPage(1));
  const filtered = !!(status || from || to || q);

  return (
    <>
      <PageHeader title="Bookings" intro="Every booking across all customers. Open one to change its status." />

      <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1fr_1fr]">
        <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search customer or service" aria-label="Search" />
        <Select value={status} onChange={(e) => reset(setStatus)(e.target.value)} aria-label="Status">
          <option value="">Any status</option>
          {STATUSES.map((s) => <option key={s} value={s}>{STATUS_SHORT[s]}</option>)}
        </Select>
        <Input type="date" value={from} onChange={(e) => reset(setFrom)(e.target.value)} aria-label="From date" title="From date" />
        <Input type="date" value={to} min={from} onChange={(e) => reset(setTo)(e.target.value)} aria-label="To date" title="To date" />
        <Select value={sort} onChange={(e) => reset(setSort)(e.target.value)} aria-label="Sort">
          <option value="scheduled_at:desc">Visit date: latest</option>
          <option value="scheduled_at:asc">Visit date: soonest</option>
          <option value="created_at:desc">Recently booked</option>
          <option value="total_price:desc">Highest value</option>
        </Select>
      </div>

      {error ? (
        <ErrorNote message={error.message} onRetry={reload} />
      ) : loading && !data ? (
        <Loading />
      ) : data && data.total === 0 ? (
        <Empty title={filtered ? "No bookings match those filters" : "No bookings yet"}>
          {filtered ? "Loosen the filters to see more." : "They'll appear here as soon as customers start booking."}
        </Empty>
      ) : (
        data && (
          <>
            <div className={`overflow-x-auto ${loading ? "opacity-60" : ""}`}>
              <table className="w-full min-w-[640px] text-left">
                <thead className="border-b border-line-strong text-[13px] text-ink-soft">
                  <tr>
                    <th className="py-2 pr-4 font-medium">#</th>
                    <th className="py-2 pr-4 font-medium">Customer</th>
                    <th className="py-2 pr-4 font-medium">Service</th>
                    <th className="py-2 pr-4 font-medium">Visit</th>
                    <th className="py-2 pr-4 font-medium">Status</th>
                    <th className="py-2 text-right font-medium">Total</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((b) => (
                    <tr key={b.id} onClick={() => setOpen(b)} className="cursor-pointer border-b border-line hover:bg-sheet/70">
                      <td className="num py-3 pr-4 text-ink-soft">{b.id}</td>
                      <td className="py-3 pr-4">{b.user.full_name}</td>
                      <td className="py-3 pr-4">{b.service.name}</td>
                      <td className="num py-3 pr-4 text-[14px]">{formatDateTime(b.scheduled_at)}</td>
                      <td className="py-3 pr-4"><StatusMark status={b.status} /></td>
                      <td className="num py-3 text-right">{formatMoney(b.total_price)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager page={data.page} pages={data.pages} total={data.total} size={data.size} onChange={setPage} />
          </>
        )
      )}
      <BookingDialog booking={open} mode="admin" onClose={() => setOpen(null)} onChanged={reload} />
    </>
  );
}

export default function AdminBookings() {
  return (
    <Suspense fallback={<Loading />}>
      <Bookings />
    </Suspense>
  );
}
