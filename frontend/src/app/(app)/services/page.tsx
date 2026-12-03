"use client";

import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { Empty, ErrorNote, Input, Loading, PageHeader, Pager, Select } from "@/components/ui";
import { ServiceRow } from "@/components/ServiceRow";
import { qs } from "@/lib/api";
import { useApi, useClampPage } from "@/lib/useApi";
import type { Page, Service } from "@/lib/types";

const SORTS: Record<string, { sort: string; order: string }> = {
  newest: { sort: "created_at", order: "desc" },
  "price-asc": { sort: "price", order: "asc" },
  "price-desc": { sort: "price", order: "desc" },
  name: { sort: "name", order: "asc" },
};

export default function ServicesPage() {
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [sortKey, setSortKey] = useState("newest");
  const [page, setPage] = useState(1);

  // Debounce typing so we don't query on every keystroke.
  useEffect(() => {
    const t = setTimeout(() => {
      setQ(search);
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [search]);

  const cats = useApi<string[]>("/services/categories");
  const { data, error, loading, reload } = useApi<Page<Service>>(
    `/services${qs({ q, category, ...SORTS[sortKey], page, size: 8 })}`,
  );
  useClampPage(data, setPage);

  return (
    <>
      <PageHeader title="Services" intro="Everything we offer, with the price and time upfront. Pick one to see availability." />

      <div className="mb-6 flex flex-wrap items-center gap-4">
        <div className="relative min-w-60 flex-1">
          <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-soft" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search, e.g. “plumbing”" className="pl-9" aria-label="Search services" />
        </div>
        <Select value={sortKey} onChange={(e) => (setSortKey(e.target.value), setPage(1))} className="w-auto!" aria-label="Sort">
          <option value="newest">Newest first</option>
          <option value="price-asc">Price: low to high</option>
          <option value="price-desc">Price: high to low</option>
          <option value="name">Name A–Z</option>
        </Select>
      </div>

      <div className="mb-2 flex flex-wrap gap-x-6 gap-y-1 text-[14px]" role="tablist" aria-label="Category">
        {["", ...(cats.data ?? [])].map((c) => (
          <button
            key={c || "all"}
            role="tab"
            aria-selected={category === c}
            onClick={() => (setCategory(c), setPage(1))}
            className={`border-b-2 py-1.5 ${category === c ? "border-brick text-ink" : "border-transparent text-ink-soft hover:text-ink"}`}
          >
            {c || "All"}
          </button>
        ))}
      </div>

      {error ? (
        <ErrorNote message={error.message} onRetry={reload} />
      ) : loading && !data ? (
        <Loading />
      ) : data && data.total === 0 ? (
        <Empty title="Nothing matches that">Try a different search word or clear the category filter.</Empty>
      ) : (
        data && (
          <div className={loading ? "opacity-60 transition-opacity" : ""}>
            <ul>{data.items.map((s) => <ServiceRow key={s.id} service={s} />)}</ul>
            <Pager page={data.page} pages={data.pages} total={data.total} size={data.size} onChange={setPage} />
          </div>
        )
      )}
    </>
  );
}
