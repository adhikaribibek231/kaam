"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { toast } from "sonner";
import { Plus } from "lucide-react";
import { Button, Dialog, Empty, ErrorNote, Field, Input, Loading, PageHeader, Pager, Textarea } from "@/components/ui";
import { api, applyFieldErrors, qs } from "@/lib/api";
import { formatDuration, formatMoney } from "@/lib/format";
import { useApi, useClampPage } from "@/lib/useApi";
import type { Page, Service } from "@/lib/types";

const num = (msg: string) => z.number({ error: msg });
const schema = z.object({
  name: z.string().trim().min(2, "Give it a name (at least 2 characters)").max(150),
  category: z.string().trim().min(2, "Add a category").max(60),
  description: z.string().max(5000),
  price: num("Enter a price").min(0, "Price can't be negative").max(1_000_000),
  duration_minutes: num("Enter minutes").int("Whole minutes only").min(5, "At least 5 minutes").max(1440),
  capacity: num("Enter a number").int("Whole number").min(1, "At least 1").max(1000),
  is_active: z.boolean(),
});
type Values = z.infer<typeof schema>;

const blank: Values = { name: "", category: "", description: "", price: 0, duration_minutes: 60, capacity: 1, is_active: true };

function ServiceForm({ service, categories, onDone }: { service: Service | null; categories: string[]; onDone: (saved: boolean) => void }) {
  const [error, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: service ? { ...service } : blank });

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null);
    try {
      if (service) await api(`/services/${service.id}`, { method: "PATCH", json: v });
      else await api("/services", { method: "POST", json: v });
      toast.success(service ? "Service updated" : "Service created");
      onDone(true);
    } catch (e) {
      if (!applyFieldErrors(e, setError as never)) setFormError(e instanceof Error ? e.message : "Couldn't save");
    }
  });

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      {error && <ErrorNote message={error} />}
      <Field label="Name" error={errors.name?.message}><Input {...register("name")} autoFocus /></Field>
      <Field label="Category" error={errors.category?.message}>
        <Input list="categories" {...register("category")} />
        <datalist id="categories">{categories.map((c) => <option key={c} value={c} />)}</datalist>
      </Field>
      <Field label="Description" error={errors.description?.message}><Textarea {...register("description")} /></Field>
      <div className="grid grid-cols-3 gap-4">
        <Field label="Price (USD)" error={errors.price?.message}>
          <Input type="number" step="0.01" min="0" inputMode="decimal" {...register("price", { valueAsNumber: true })} />
        </Field>
        <Field label="Minutes" error={errors.duration_minutes?.message}>
          <Input type="number" min="5" step="5" {...register("duration_minutes", { valueAsNumber: true })} />
        </Field>
        <Field label="Per slot" error={errors.capacity?.message} hint="Bookings per time slot">
          <Input type="number" min="1" {...register("capacity", { valueAsNumber: true })} />
        </Field>
      </div>
      <label className="flex items-center gap-2.5">
        <input type="checkbox" {...register("is_active")} className="h-4 w-4 accent-brick" />
        <span>Available to customers</span>
      </label>
      <div className="flex gap-2 border-t border-line pt-4">
        <Button type="submit" variant="primary" loading={isSubmitting}>{service ? "Save changes" : "Create service"}</Button>
        <Button type="button" variant="quiet" onClick={() => onDone(false)}>Cancel</Button>
      </div>
    </form>
  );
}

export default function AdminServices() {
  const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useApi<Page<Service>>(`/services${qs({ include_inactive: true, sort: "name", order: "asc", page, size: 10 })}`);
  useClampPage(data, setPage);
  const cats = useApi<string[]>("/services/categories");
  const [editing, setEditing] = useState<Service | "new" | null>(null);
  const [deleting, setDeleting] = useState<Service | null>(null);
  const [busy, setBusy] = useState(false);

  async function toggle(s: Service) {
    try {
      await api(`/services/${s.id}`, { method: "PATCH", json: { is_active: !s.is_active } });
      toast.success(s.is_active ? `${s.name} hidden from customers` : `${s.name} is live`);
      reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Couldn't update");
    }
  }

  async function remove(s: Service) {
    setBusy(true);
    try {
      await api(`/services/${s.id}`, { method: "DELETE" });
      toast.success("Service deleted");
      setDeleting(null);
      reload();
      cats.reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Couldn't delete");
      setDeleting(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Services"
        intro="What customers can book. Hide a service to pause it without losing its history."
        action={<Button variant="primary" onClick={() => setEditing("new")}><Plus size={16} /> New service</Button>}
      />
      {error ? (
        <ErrorNote message={error.message} onRetry={reload} />
      ) : loading && !data ? (
        <Loading />
      ) : data && data.total === 0 ? (
        <Empty title="No services yet" action={<Button variant="primary" onClick={() => setEditing("new")}>Add the first one</Button>}>
          Customers will see services here once you add them.
        </Empty>
      ) : (
        data && (
          <>
            <div className={`overflow-x-auto ${loading ? "opacity-60" : ""}`}>
              <table className="w-full min-w-[680px] text-left">
                <thead className="border-b border-line-strong text-[13px] text-ink-soft">
                  <tr>
                    <th className="py-2 pr-4 font-medium">Service</th>
                    <th className="py-2 pr-4 font-medium">Time</th>
                    <th className="py-2 pr-4 text-right font-medium">Price</th>
                    <th className="py-2 pr-4 font-medium">Shown</th>
                    <th className="py-2 text-right font-medium"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((s) => (
                    <tr key={s.id} className={`border-b border-line ${s.is_active ? "" : "text-ink-soft"}`}>
                      <td className="py-3 pr-4">
                        <span className="font-serif text-lg">{s.name}</span>
                        <span className="block text-[13px] text-ink-soft">{s.category} · {s.capacity} per slot</span>
                      </td>
                      <td className="num py-3 pr-4 text-[14px]">{formatDuration(s.duration_minutes)}</td>
                      <td className="num py-3 pr-4 text-right">{formatMoney(s.price)}</td>
                      <td className="py-3 pr-4">
                        <button
                          role="switch"
                          aria-checked={s.is_active}
                          aria-label={`${s.name} available`}
                          onClick={() => toggle(s)}
                          className={`relative h-5 w-9 rounded-full transition-colors ${s.is_active ? "bg-moss" : "bg-line-strong"}`}
                        >
                          <span className={`absolute left-0.5 top-0.5 h-4 w-4 rounded-full bg-sheet transition-transform ${s.is_active ? "translate-x-4" : ""}`} />
                        </button>
                      </td>
                      <td className="whitespace-nowrap py-3 text-right text-[14px]">
                        <button onClick={() => setEditing(s)} className="underline underline-offset-4 hover:text-brick">Edit</button>
                        <button onClick={() => setDeleting(s)} className="ml-4 text-ink-soft underline underline-offset-4 hover:text-brick">Delete</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager page={data.page} pages={data.pages} total={data.total} size={data.size} onChange={setPage} />
          </>
        )
      )}

      <Dialog open={editing !== null} onClose={() => setEditing(null)} title={editing === "new" ? "New service" : "Edit service"}>
        {editing && (
          <ServiceForm
            key={editing === "new" ? "new" : editing.id}
            service={editing === "new" ? null : editing}
            categories={cats.data ?? []}
            onDone={(saved) => {
              setEditing(null);
              if (saved) {
                reload();
                cats.reload();
              }
            }}
          />
        )}
      </Dialog>

      <Dialog open={!!deleting} onClose={() => setDeleting(null)} title="Delete this service?">
        <p className="text-ink-soft">
          <span className="text-ink">{deleting?.name}</span> will be removed for good. If it already has bookings the system will refuse, and you can hide it instead.
        </p>
        <div className="mt-5 flex gap-2">
          <Button variant="danger" loading={busy} onClick={() => deleting && remove(deleting)}>Delete service</Button>
          <Button variant="quiet" onClick={() => setDeleting(null)}>Keep it</Button>
        </div>
      </Dialog>
    </>
  );
}
