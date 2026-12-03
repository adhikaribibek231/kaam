"use client";

import { use, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { toast } from "sonner";
import { ArrowLeft } from "lucide-react";
import { Button, ErrorNote, Field, Input, Loading, Textarea } from "@/components/ui";
import { api, applyFieldErrors, ApiError } from "@/lib/api";
import { formatDuration, formatMoney, formatTime } from "@/lib/format";
import { useApi } from "@/lib/useApi";
import { qs } from "@/lib/api";
import type { Booking, Service, SlotAvailability } from "@/lib/types";

const OPEN_HOUR = 9;
const LAST_START_HOUR = 17;
const LEAD_MINUTES = 30; // keep in sync with MIN_BOOKING_LEAD_MINUTES on the API

const schema = z.object({
  contact_phone: z.string().trim().regex(/^[0-9+()\-\s]{7,30}$/, "Enter a phone number we can reach you on"),
  address: z.string().trim().min(5, "Where should we come? (at least 5 characters)").max(255),
  notes: z.string().max(2000, "Keep notes under 2000 characters").optional(),
});
type Values = z.infer<typeof schema>;

const toInputDate = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

export default function BookPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const service = useApi<Service>(`/services/${id}`);

  const [loadedAt] = useState(() => Date.now());
  const today = useMemo(() => new Date(loadedAt), [loadedAt]);
  const tomorrow = useMemo(() => new Date(loadedAt + 86_400_000), [loadedAt]);
  const [date, setDate] = useState(toInputDate(tomorrow));
  const [slot, setSlot] = useState<string | null>(null);
  const [slotError, setSlotError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  // Local-time day boundaries, sent to the API as UTC instants.
  const [y, m, d] = date.split("-").map(Number);
  const dayStart = new Date(y, m - 1, d, 0, 0, 0);
  const dayEnd = new Date(y, m - 1, d + 1, 0, 0, 0);
  const avail = useApi<SlotAvailability[]>(
    service.data ? `/services/${id}/availability${qs({ start: dayStart.toISOString(), end: dayEnd.toISOString() })}` : null,
  );

  const slots = useMemo(() => {
    const taken = new Map((avail.data ?? []).map((a) => [new Date(a.scheduled_at).getTime(), a]));
    const cap = service.data?.capacity ?? 1;
    return Array.from({ length: LAST_START_HOUR - OPEN_HOUR + 1 }, (_, i) => {
      const start = new Date(y, m - 1, d, OPEN_HOUR + i, 0, 0);
      const info = taken.get(start.getTime());
      const left = info ? info.available : cap;
      const past = start.getTime() < loadedAt + LEAD_MINUTES * 60_000;
      return { iso: start.toISOString(), label: formatTime(start), left, disabled: past || left === 0, past };
    });
  }, [avail.data, y, m, d, service.data?.capacity, loadedAt]);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null);
    if (!slot) return setSlotError("Pick a time for your visit");
    try {
      await api<Booking>("/bookings", {
        method: "POST",
        json: { service_id: Number(id), scheduled_at: slot, contact_phone: v.contact_phone, address: v.address, notes: v.notes || null },
      });
      toast.success("Booking requested. We'll confirm it shortly.");
      router.push("/bookings");
    } catch (e) {
      if (e instanceof ApiError && (e.code === "slot_full" || e.code === "duplicate_booking")) {
        setSlot(null);
        avail.reload();
      }
      if (!applyFieldErrors(e, setError as never)) setFormError(e instanceof Error ? e.message : "Couldn't create the booking");
    }
  },
    // Also flag a missing time slot when other fields are invalid, so every problem shows at once.
    () => {
      if (!slot) setSlotError("Pick a time for your visit");
    },
  );

  if (service.loading) return <Loading />;
  if (service.error || !service.data) return <ErrorNote message={service.error?.message ?? "Service not found"} onRetry={service.reload} />;
  const s = service.data;
  if (!s.is_active) return <ErrorNote message="This service is currently unavailable." />;

  return (
    <>
      <Link href={`/services/${s.id}`} className="mb-8 inline-flex items-center gap-1.5 text-[14px] text-ink-soft hover:text-ink">
        <ArrowLeft size={15} /> {s.name}
      </Link>
      <h1 className="text-4xl">Book a visit</h1>

      <form onSubmit={onSubmit} noValidate className="mt-10 grid gap-12 md:grid-cols-[1fr_280px]">
        <div className="space-y-9">
          {formError && <ErrorNote message={formError} />}

          <section>
            <h2 className="mb-4 text-xl">1. When</h2>
            <Field label="Date">
              <Input
                type="date"
                value={date}
                min={toInputDate(today)}
                onChange={(e) => e.target.value && (setDate(e.target.value), setSlot(null), setSlotError(null))}
                className="w-auto!"
              />
            </Field>
            <p className="mb-2 mt-5 text-[13px] font-medium">Start time</p>
            {avail.error ? (
              <ErrorNote message="Couldn't check availability." onRetry={avail.reload} />
            ) : (
              <div className={`grid grid-cols-3 gap-2 sm:grid-cols-5 ${avail.loading ? "opacity-50" : ""}`} role="radiogroup" aria-label="Start time">
                {slots.map((t) => (
                  <button
                    key={t.iso}
                    type="button"
                    role="radio"
                    aria-checked={slot === t.iso}
                    disabled={t.disabled}
                    onClick={() => (setSlot(t.iso), setSlotError(null))}
                    className={`rounded-sm border px-2 py-2 text-[14px] leading-tight transition-colors ${
                      slot === t.iso
                        ? "border-ink bg-ink text-sheet"
                        : "border-line-strong bg-sheet hover:border-ink disabled:border-line disabled:bg-transparent disabled:text-ink-soft/50 disabled:line-through disabled:hover:border-line"
                    }`}
                  >
                    <span className="num block">{t.label}</span>
                    {!t.past && t.left === 0 && <span className="block text-[11px] no-underline">full</span>}
                    {!t.past && t.left > 0 && s.capacity > 1 && <span className="block text-[11px] opacity-70">{t.left} left</span>}
                  </button>
                ))}
              </div>
            )}
            {slotError && <p role="alert" className="mt-2 text-xs text-brick">{slotError}</p>}
          </section>

          <section className="space-y-5">
            <h2 className="text-xl">2. Where &amp; how to reach you</h2>
            <Field label="Address" error={errors.address?.message}>
              <Input autoComplete="street-address" placeholder="House no., street, area" {...register("address")} />
            </Field>
            <Field label="Phone" error={errors.contact_phone?.message}>
              <Input type="tel" autoComplete="tel" {...register("contact_phone")} />
            </Field>
            <Field label="Anything we should know? (optional)" error={errors.notes?.message}>
              <Textarea placeholder="Gate code, pets, which tap is leaking…" {...register("notes")} />
            </Field>
          </section>
        </div>

        <aside className="h-fit border border-line-strong bg-sheet p-6 md:sticky md:top-8">
          <p className="font-serif text-xl">{s.name}</p>
          <p className="mt-1 text-[13px] text-ink-soft">{formatDuration(s.duration_minutes)}</p>
          <div className="my-5 border-t border-dotted border-line-strong" />
          <p className="text-[13px] text-ink-soft">When</p>
          <p className="min-h-6">{slot ? `${new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long" }).format(new Date(slot))}, ${formatTime(new Date(slot))}` : "Not chosen yet"}</p>
          <div className="my-5 flex items-baseline justify-between border-t border-line pt-4">
            <span>Total</span>
            <span className="num font-serif text-2xl">{formatMoney(s.price)}</span>
          </div>
          <Button type="submit" variant="primary" className="w-full" loading={isSubmitting}>
            Request booking
          </Button>
          <p className="mt-3 text-[12px] text-ink-soft">You pay after the job is done.</p>
        </aside>
      </form>
    </>
  );
}
