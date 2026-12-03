"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";

export function Brand() {
  return (
    <Link href="/" className="font-serif text-2xl tracking-tight">
      Kaam<span className="text-brick">.</span>
    </Link>
  );
}

const customerLinks = [
  { href: "/dashboard", label: "Overview" },
  { href: "/services", label: "Services" },
  { href: "/bookings", label: "My bookings" },
];
const adminLinks = [
  { href: "/admin", label: "Overview", exact: true },
  { href: "/admin/bookings", label: "Bookings" },
  { href: "/admin/services", label: "Services" },
  { href: "/admin/users", label: "Customers" },
];

export function Nav() {
  const { user, logout } = useAuth();
  const path = usePathname();
  const router = useRouter();
  const links = user?.role === "ADMIN" ? adminLinks : customerLinks;

  const active = (l: { href: string; exact?: boolean }) =>
    l.exact || l.href === "/dashboard" ? path === l.href : path.startsWith(l.href);

  return (
    <header className="border-b border-line bg-paper/90 backdrop-blur">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-8 gap-y-2 px-5 py-3.5">
        <Brand />
        <nav className="order-3 -mb-3.5 flex w-full gap-6 overflow-x-auto sm:order-none sm:mb-0 sm:w-auto" aria-label="Main">
          {links.map((l) => (
            <Link
              key={l.href}
              href={l.href}
              aria-current={active(l) ? "page" : undefined}
              className={`whitespace-nowrap border-b-2 py-2.5 text-[14px] sm:py-1 ${
                active(l) ? "border-brick text-ink" : "border-transparent text-ink-soft hover:text-ink"
              }`}
            >
              {l.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-4 text-[14px]">
          <span className="hidden text-ink-soft sm:inline">
            {user?.full_name}
            {user?.role === "ADMIN" && <span className="ml-2 rounded-sm border border-line-strong px-1.5 py-0.5 text-[11px]">admin</span>}
          </span>
          <button
            onClick={async () => {
              await logout();
              router.replace("/login");
            }}
            className="text-ink-soft underline-offset-4 hover:text-ink hover:underline"
          >
            Sign out
          </button>
        </div>
      </div>
    </header>
  );
}
