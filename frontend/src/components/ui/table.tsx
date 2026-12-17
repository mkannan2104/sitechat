"use client";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "@/lib/cn";
import { Button } from "./button";

export function Table({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cn("overflow-x-auto", className)}><table className="w-full min-w-[640px] text-left text-sm">{children}</table></div>;
}
export function Th({ children, className, sort, active, order, onSort }: {
  children?: React.ReactNode; className?: string; sort?: string; active?: boolean; order?: "asc" | "desc"; onSort?: (k: string) => void }) {
  return (
    <th scope="col" className={cn("border-b border-line bg-slate-50/70 px-4 py-2.5 text-xs font-medium uppercase tracking-wide text-slate-500 whitespace-nowrap", className)}
        aria-sort={active ? (order === "asc" ? "ascending" : "descending") : undefined}>
      {sort && onSort ? (
        <button type="button" onClick={() => onSort(sort)} className="inline-flex items-center gap-1 uppercase hover:text-ink">
          {children}{active && (order === "asc" ? <ArrowUp className="size-3" /> : <ArrowDown className="size-3" />)}
        </button>) : children}
    </th>
  );
}
export function Td({ children, className, ...rest }: React.TdHTMLAttributes<HTMLTableCellElement>) {
  return <td className={cn("border-b border-line px-4 py-3 align-middle", className)} {...rest}>{children}</td>;
}

export function Pagination({ page, pages, total, onPage, noun = "results" }: { page: number; pages: number; total: number; onPage: (p: number) => void; noun?: string }) {
  if (total === 0) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm text-muted">
      <span>{total.toLocaleString()} {noun} · page {page} of {pages}</span>
      <div className="flex gap-2">
        <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Previous page"><ChevronLeft className="size-4" />Previous</Button>
        <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label="Next page">Next<ChevronRight className="size-4" /></Button>
      </div>
    </div>
  );
}
