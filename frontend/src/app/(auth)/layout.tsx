import { Brand } from "@/components/Nav";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_minmax(420px,520px)]">
      <aside className="hidden flex-col justify-between border-r border-line p-12 lg:flex">
        <Brand />
        <div className="max-w-md">
          <p className="font-serif text-4xl leading-tight">
            The leaky tap, the overdue deep clean, the AC that rattles. Sorted, with a time that suits you.
          </p>
          <p className="mt-6 text-ink-soft">
            Pick a service, choose a slot, and a vetted professional turns up. No phone tag.
          </p>
        </div>
        <p className="text-[13px] text-ink-soft">Kaam: home services, booked in a minute.</p>
      </aside>
      <main className="flex flex-col justify-center bg-sheet px-6 py-12 sm:px-14">
        <div className="mb-10 lg:hidden">
          <Brand />
        </div>
        <div className="mx-auto w-full max-w-sm">{children}</div>
      </main>
    </div>
  );
}
