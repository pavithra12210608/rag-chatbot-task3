import type { ReactNode } from "react";

export function StatCard({ label, value, icon, tone }: { label: string; value: number | null; icon: ReactNode; tone: "slate" | "emerald" | "indigo" | "red" }) {
  const tones = {
    slate: "bg-slate-100 text-slate-600",
    emerald: "bg-emerald-50 text-emerald-600",
    indigo: "bg-indigo-50 text-indigo-600",
    red: "bg-red-50 text-red-600",
  };

  return (
    <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-lg ${tones[tone]}`} aria-hidden="true">
        {icon}
      </span>
      <div>
        <p className="text-sm text-slate-500">{label}</p>
        {value === null ? (
          <div className="skeleton mt-1 h-7 w-12 rounded" aria-label="Loading" />
        ) : (
          <p className="text-2xl font-semibold tabular-nums text-slate-900">{value}</p>
        )}
      </div>
    </div>
  );
}
