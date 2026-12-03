"use client";

import { use } from "react";
import Link from "next/link";
import { ArrowLeft, Clock, Users } from "lucide-react";
import { ErrorNote, Loading } from "@/components/ui";
import { formatDuration, formatMoney } from "@/lib/format";
import { useApi } from "@/lib/useApi";
import type { Service } from "@/lib/types";

export default function ServiceDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: s, error, loading, reload } = useApi<Service>(`/services/${id}`);

  if (loading) return <Loading />;
  if (error?.status === 404)
    return (
      <div>
        <p className="font-serif text-2xl">That service isn&apos;t available.</p>
        <Link href="/services" className="mt-3 inline-block underline underline-offset-4">
          Back to all services
        </Link>
      </div>
    );
  if (error || !s) return <ErrorNote message={error?.message ?? "Couldn't load this service"} onRetry={reload} />;

  return (
    <>
      <Link href="/services" className="mb-8 inline-flex items-center gap-1.5 text-[14px] text-ink-soft hover:text-ink">
        <ArrowLeft size={15} /> All services
      </Link>
      <div className="grid gap-12 md:grid-cols-[1fr_300px]">
        <article>
          <p className="text-[13px] text-ink-soft">{s.category}</p>
          <h1 className="mt-1 text-4xl sm:text-5xl">{s.name}</h1>
          <p className="mt-6 max-w-xl whitespace-pre-line text-[17px] leading-relaxed">{s.description || "No description yet."}</p>
          <ul className="mt-8 space-y-2 text-ink-soft">
            <li className="flex items-center gap-2.5"><Clock size={16} /> About {formatDuration(s.duration_minutes)}</li>
            <li className="flex items-center gap-2.5"><Users size={16} /> {s.capacity === 1 ? "One booking per time slot" : `Up to ${s.capacity} bookings per time slot`}</li>
          </ul>
        </article>

        <aside className="h-fit border border-line-strong bg-sheet p-6 md:sticky md:top-8">
          <p className="text-[13px] text-ink-soft">Price</p>
          <p className="num font-serif text-4xl">{formatMoney(s.price)}</p>
          {s.is_active ? (
            <Link href={`/services/${s.id}/book`} className="mt-6 block rounded-sm bg-brick py-2.5 text-center font-medium text-sheet hover:bg-brick-dark">
              Choose a time
            </Link>
          ) : (
            <p className="mt-6 rounded-sm bg-paper px-3 py-2.5 text-center text-[14px] text-ink-soft">Currently unavailable</p>
          )}
          <p className="mt-3 text-center text-[12px] text-ink-soft">Free cancellation until the job starts.</p>
        </aside>
      </div>
    </>
  );
}
