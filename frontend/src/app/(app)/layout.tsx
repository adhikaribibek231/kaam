"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Nav } from "@/components/Nav";
import { Loading } from "@/components/ui";
import { useAuth } from "@/lib/auth";

/** Everything inside (app) needs a session. Admin pages additionally need the ADMIN role. */
export default function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const path = usePathname();
  const adminArea = path.startsWith("/admin");

  useEffect(() => {
    if (loading) return;
    if (!user) router.replace(`/login?next=${encodeURIComponent(path)}`);
    else if (adminArea && user.role !== "ADMIN") router.replace("/dashboard");
    else if (!adminArea && user.role === "ADMIN" && path === "/dashboard") router.replace("/admin");
  }, [loading, user, adminArea, path, router]);

  if (loading || !user || (adminArea && user.role !== "ADMIN")) {
    return (
      <div className="mx-auto max-w-5xl px-5">
        <Loading />
      </div>
    );
  }

  return (
    <>
      <Nav />
      <main className="mx-auto max-w-5xl px-5 py-10">{children}</main>
    </>
  );
}
