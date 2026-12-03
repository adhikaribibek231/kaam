"use client";

import { useEffect, useState } from "react";
import { ArrowDown, ArrowUp } from "lucide-react";
import { ErrorNote, Input, Loading, PageHeader, Pager, Select } from "@/components/ui";
import { qs } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useApi, useClampPage } from "@/lib/useApi";
import type { Page, User } from "@/lib/types";

type SortKey = "full_name" | "email" | "role" | "created_at";
type Order = "asc" | "desc";

const COLUMNS: { key: SortKey; label: string; align?: "right" }[] = [
  { key: "full_name", label: "Name" },
  { key: "email", label: "Email" },
  { key: "role", label: "Role" },
  { key: "created_at", label: "Joined", align: "right" },
];

export default function AdminUsers() {
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [role, setRole] = useState("");
  const [sort, setSort] = useState<SortKey>("created_at");
  const [order, setOrder] = useState<Order>("desc");
  const [page, setPage] = useState(1);

  useEffect(() => {
    const t = setTimeout(() => (setQ(search), setPage(1)), 300);
    return () => clearTimeout(t);
  }, [search]);

  const { data, error, loading, reload } = useApi<Page<User>>(`/users${qs({ q, role, sort, order, page, size: 12 })}`);
  useClampPage(data, setPage);

  // Click a column to sort by it; click again to flip direction. Dates start newest-first, text A–Z.
  function toggleSort(key: SortKey) {
    if (key === sort) setOrder(order === "asc" ? "desc" : "asc");
    else {
      setSort(key);
      setOrder(key === "created_at" ? "desc" : "asc");
    }
    setPage(1);
  }

  return (
    <>
      <PageHeader title="Customers" intro="People with an account. Click a column heading to sort." />
      <div className="mb-6 flex flex-wrap gap-3">
        <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name or email" className="max-w-xs" aria-label="Search" />
        <Select value={role} onChange={(e) => (setRole(e.target.value), setPage(1))} className="w-auto!" aria-label="Role">
          <option value="">Everyone</option>
          <option value="CUSTOMER">Customers</option>
          <option value="ADMIN">Admins</option>
        </Select>
      </div>
      {error ? (
        <ErrorNote message={error.message} onRetry={reload} />
      ) : loading && !data ? (
        <Loading />
      ) : (
        data && (
          <>
            <div className={`overflow-x-auto ${loading ? "opacity-60 transition-opacity" : ""}`}>
              <table className="w-full min-w-[520px] text-left">
                <thead className="border-b border-line-strong text-[13px] text-ink-soft">
                  <tr>
                    {COLUMNS.map((c) => {
                      const active = sort === c.key;
                      return (
                        <th
                          key={c.key}
                          scope="col"
                          aria-sort={active ? (order === "asc" ? "ascending" : "descending") : "none"}
                          className={`py-2 font-medium ${c.align === "right" ? "text-right" : "pr-4"}`}
                        >
                          <button
                            onClick={() => toggleSort(c.key)}
                            className={`inline-flex items-center gap-1 hover:text-ink ${active ? "text-ink" : ""}`}
                          >
                            {c.label}
                            {active && (order === "asc" ? <ArrowUp size={13} /> : <ArrowDown size={13} />)}
                          </button>
                        </th>
                      );
                    })}
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((u) => (
                    <tr key={u.id} className="border-b border-line">
                      <td className="py-3 pr-4">{u.full_name}</td>
                      <td className="py-3 pr-4 text-ink-soft">{u.email}</td>
                      <td className="py-3 pr-4 text-[14px]">{u.role === "ADMIN" ? "Admin" : "Customer"}</td>
                      <td className="num py-3 text-right text-[14px] text-ink-soft">{formatDate(u.created_at)}</td>
                    </tr>
                  ))}
                  {data.total === 0 && (
                    <tr>
                      <td colSpan={4} className="py-10 text-center text-ink-soft">
                        No one matches that search.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
            <Pager page={data.page} pages={data.pages} total={data.total} size={data.size} onChange={setPage} />
          </>
        )
      )}
    </>
  );
}
