import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/feedback";

export function StatTile({ label, value, hint, icon: Icon, loading }: { label: string; value: React.ReactNode; hint?: React.ReactNode; icon?: React.ComponentType<{ className?: string }>; loading?: boolean }) {
  return (
    <Card className="p-4 sm:p-5">
      <div className="flex items-center justify-between gap-2">
        <p className="truncate text-[13px] font-medium text-muted" title={label}>{label}</p>
        {Icon && <Icon className="size-4 shrink-0 text-slate-400" />}
      </div>
      {loading ? <Skeleton className="mt-3 h-7 w-20" /> : <p className="mt-2 text-2xl font-semibold tracking-tight text-ink tabular-nums">{value}</p>}
      {hint && !loading && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </Card>
  );
}
