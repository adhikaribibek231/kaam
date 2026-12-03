import Link from "next/link";
import { formatDuration, formatMoney } from "@/lib/format";
import type { Service } from "@/lib/types";

/** A line on a rate card: name ........ price */
export function ServiceRow({ service: s }: { service: Service }) {
  return (
    <li>
      <Link href={`/services/${s.id}`} className="group block border-b border-line py-5 first:border-t">
        <div className="flex items-baseline gap-3">
          <h3 className="text-xl group-hover:text-brick">{s.name}</h3>
          <span className="flex-1 translate-y-[-4px] border-b border-dotted border-line-strong" />
          <span className="num font-serif text-xl">{formatMoney(s.price)}</span>
        </div>
        <p className="mt-1 line-clamp-1 max-w-2xl text-ink-soft">{s.description}</p>
        <p className="mt-1.5 text-[13px] text-ink-soft">
          {s.category} · {formatDuration(s.duration_minutes)}
          {!s.is_active && <span className="ml-2 text-brick">· inactive</span>}
        </p>
      </Link>
    </li>
  );
}
