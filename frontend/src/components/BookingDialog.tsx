"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Button, Dialog, StatusMark, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDateTime, formatMoney, STATUS_SHORT } from "@/lib/format";
import type { Booking, BookingStatus } from "@/lib/types";

interface Props {
  booking: Booking | null;
  mode: "customer" | "admin";
  onClose: () => void;
  onChanged: () => void;
}

const NEXT_LABEL: Record<BookingStatus, string> = {
  PENDING: "Mark pending",
  CONFIRMED: "Confirm booking",
  IN_PROGRESS: "Start job",
  COMPLETED: "Mark completed",
  CANCELLED: "Cancel booking",
};

export function BookingDialog({ booking: b, mode, onClose, onChanged }: Props) {
  const [reason, setReason] = useState("");
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);

  function close() {
    setAsking(false);
    setReason("");
    onClose();
  }

  async function run(label: string, fn: () => Promise<unknown>, done: string) {
    setBusy(label);
    try {
      await fn();
      toast.success(done);
      onChanged();
      close();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "That didn't work");
      onChanged(); // state may have moved on under us: refresh the list
    } finally {
      setBusy(null);
    }
  }

  const cancel = () =>
    run(
      "CANCELLED",
      () =>
        mode === "admin"
          ? api(`/admin/bookings/${b!.id}/status`, { method: "PATCH", json: { status: "CANCELLED", reason: reason || null } })
          : api(`/bookings/${b!.id}/cancel`, { method: "POST", json: { reason: reason || null } }),
      "Booking cancelled",
    );

  const move = (status: BookingStatus) =>
    run(status, () => api(`/admin/bookings/${b!.id}/status`, { method: "PATCH", json: { status } }), `Marked ${STATUS_SHORT[status].toLowerCase()}`);

  const rows: [string, React.ReactNode][] = b
    ? [
        ["When", formatDateTime(b.scheduled_at)],
        ["Where", b.address],
        ["Phone", b.contact_phone],
        ...(mode === "admin" ? ([["Customer", `${b.user.full_name} (${b.user.email})`]] as [string, React.ReactNode][]) : []),
        ["Total", <span key="t" className="num">{formatMoney(b.total_price)}</span>],
        ...(b.notes ? ([["Notes", b.notes]] as [string, React.ReactNode][]) : []),
        ...(b.cancellation_reason ? ([["Cancelled because", b.cancellation_reason]] as [string, React.ReactNode][]) : []),
      ]
    : [];

  const showCancel = b && (mode === "admin" ? b.allowed_transitions.includes("CANCELLED") : b.can_cancel);
  const forwardMoves = b?.allowed_transitions.filter((s) => s !== "CANCELLED") ?? [];

  return (
    <Dialog open={!!b} onClose={close} title={b ? b.service.name : ""} wide>
      {b && (
        <>
          <div className="mb-5 flex items-center justify-between">
            <StatusMark status={b.status} />
            <span className="num text-[13px] text-ink-soft">Booking #{b.id}</span>
          </div>
          <dl className="divide-y divide-line border-y border-line">
            {rows.map(([k, v]) => (
              <div key={k} className="grid grid-cols-[8.5rem_1fr] gap-4 py-2.5">
                <dt className="text-ink-soft">{k}</dt>
                <dd className="break-words">{v}</dd>
              </div>
            ))}
          </dl>

          {asking ? (
            <div className="mt-5">
              <label className="mb-1.5 block text-[13px] font-medium">Reason (optional)</label>
              <Textarea value={reason} onChange={(e) => setReason(e.target.value)} maxLength={255} className="min-h-20" autoFocus />
              <div className="mt-3 flex gap-2">
                <Button variant="danger" loading={busy === "CANCELLED"} onClick={cancel}>
                  Yes, cancel it
                </Button>
                <Button variant="quiet" onClick={() => setAsking(false)}>
                  Keep booking
                </Button>
              </div>
            </div>
          ) : (
            <div className="mt-5 flex flex-wrap gap-2">
              {mode === "admin" &&
                forwardMoves.map((s) => (
                  <Button key={s} variant="primary" loading={busy === s} onClick={() => move(s)}>
                    {NEXT_LABEL[s]}
                  </Button>
                ))}
              {showCancel && (
                <Button variant="danger" onClick={() => setAsking(true)}>
                  Cancel booking
                </Button>
              )}
              {!showCancel && forwardMoves.length === 0 && (
                <p className="text-[13px] text-ink-soft">
                  {mode === "admin" ? "This booking is finished: no further changes possible." : "This booking can no longer be cancelled."}
                </p>
              )}
            </div>
          )}
        </>
      )}
    </Dialog>
  );
}
