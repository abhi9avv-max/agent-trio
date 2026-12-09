import { useEffect, useState } from "react";
import { Calendar, IndianRupee, TrendingUp, CheckSquare, ShieldAlert } from "lucide-react";
import type { DashboardMetrics } from "../../types/operations";
import { formatINR } from "../../lib/format";
import { AnimatedNumber } from "../ui/AnimatedNumber";

interface MetricStripProps {
  metrics: DashboardMetrics;
}

export function MetricStrip({ metrics }: MetricStripProps) {
  const totalTasks = metrics.pending_tasks + metrics.completed_tasks;
  const taskPct = totalTasks > 0 ? Math.round((metrics.completed_tasks / totalTasks) * 100) : 0;

  // Trigger smooth progress bar fill after mount
  const [mounted, setMounted] = useState(false);
  useEffect(() => {
    const id = window.requestAnimationFrame(() => setMounted(true));
    return () => window.cancelAnimationFrame(id);
  }, []);

  const burnWidth = mounted ? Math.min(metrics.budget_utilization_pct, 100) : 0;
  const taskWidth = mounted ? taskPct : 0;

  return (
    <section
      aria-label="Production key metrics"
      className="surface-card overflow-hidden"
    >
      <div className="grid grid-cols-2 lg:grid-cols-5 divide-y lg:divide-y-0 lg:divide-x divide-[#DCD9D0]">
        {/* 1. Active Events */}
        <div className="p-4 sm:px-5 sm:py-4.5 hover:bg-[#ECE9E0]/30 transition-colors">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-mono-num text-[11px] uppercase tracking-[0.08em] text-[#787C73]">
              <Calendar className="w-3.5 h-3.5 text-[#787C73]" />
              Active Events
            </span>
            <span className="font-mono-num text-[11px] text-[#565E4A] bg-[#E9ECE4] px-1.5 py-0.5 rounded-[4px]">
              {metrics.verified_events} verified
            </span>
          </div>
          <div className="mt-2.5 font-editorial text-[34px] leading-none font-medium text-[#242722]">
            <AnimatedNumber value={metrics.active_events} />
          </div>
          <p className="mt-2 text-[12px] text-[#53574F]">
            Scheduled across active slate
          </p>
        </div>

        {/* 2. Total Allocated Budget */}
        <div className="p-4 sm:px-5 sm:py-4.5 border-l border-[#DCD9D0] lg:border-l-0 hover:bg-[#ECE9E0]/30 transition-colors">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-mono-num text-[11px] uppercase tracking-[0.08em] text-[#787C73]">
              <IndianRupee className="w-3.5 h-3.5 text-[#787C73]" />
              Allocated
            </span>
          </div>
          <div className="mt-2.5 font-mono-num text-[22px] sm:text-[25px] leading-none font-medium text-[#242722] tracking-tight">
            <AnimatedNumber value={metrics.total_allocated_budget} formatter={formatINR} />
          </div>
          <p className="mt-2.5 text-[12px] text-[#53574F]">
            Sanctioned production ceiling
          </p>
        </div>

        {/* 3. Actual Expenditure */}
        <div className="p-4 sm:px-5 sm:py-4.5 hover:bg-[#ECE9E0]/30 transition-colors">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-mono-num text-[11px] uppercase tracking-[0.08em] text-[#787C73]">
              <TrendingUp className="w-3.5 h-3.5 text-[#787C73]" />
              Actual Spend
            </span>
            <span
              className={`font-mono-num text-[11px] font-medium ${
                metrics.budget_utilization_pct > 95 ? "text-[#D76543]" : "text-[#242722]"
              }`}
            >
              {metrics.budget_utilization_pct.toFixed(1)}%
            </span>
          </div>
          <div className="mt-2.5 font-mono-num text-[22px] sm:text-[25px] leading-none font-medium text-[#242722] tracking-tight">
            <AnimatedNumber value={metrics.actual_expenditure} formatter={formatINR} />
          </div>
          <div className="mt-3 h-1.5 w-full bg-[#ECE9E0] rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-700 ease-out ${
                metrics.budget_utilization_pct > 95 ? "bg-[#D76543]" : "bg-[#78816A]"
              }`}
              style={{ width: `${burnWidth}%` }}
            />
          </div>
        </div>

        {/* 4. Task Progress */}
        <div className="p-4 sm:px-5 sm:py-4.5 border-l border-[#DCD9D0] lg:border-l-0 hover:bg-[#ECE9E0]/30 transition-colors">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-mono-num text-[11px] uppercase tracking-[0.08em] text-[#787C73]">
              <CheckSquare className="w-3.5 h-3.5 text-[#787C73]" />
              Task Ledger
            </span>
            <span className="font-mono-num text-[11px] text-[#53574F]">
              {taskPct}% done
            </span>
          </div>
          <div className="mt-2.5 flex items-baseline gap-2">
            <span className="font-mono-num text-[26px] leading-none font-medium text-[#242722]">
              <AnimatedNumber value={metrics.pending_tasks} />
            </span>
            <span className="text-[12px] text-[#53574F]">
              pending ·{" "}
              <span className="font-mono-num">
                <AnimatedNumber value={metrics.completed_tasks} />
              </span>{" "}
              done
            </span>
          </div>
          <div className="mt-3 h-1.5 w-full bg-[#ECE9E0] rounded-full overflow-hidden">
            <div
              className="h-full bg-[#242722] rounded-full transition-all duration-700 ease-out"
              style={{ width: `${taskWidth}%` }}
            />
          </div>
        </div>

        {/* 5. Critical Risks */}
        <div
          className={`col-span-2 lg:col-span-1 p-4 sm:px-5 sm:py-4.5 transition-colors ${
            metrics.critical_risks > 0
              ? "bg-[#F7E8E3]/55 hover:bg-[#F7E8E3]/75"
              : "hover:bg-[#ECE9E0]/30"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-mono-num text-[11px] uppercase tracking-[0.08em] text-[#787C73]">
              <ShieldAlert
                className={`w-3.5 h-3.5 ${
                  metrics.critical_risks > 0 ? "text-[#D76543]" : "text-[#78816A]"
                }`}
              />
              Critical Risks
            </span>
            <span className="font-mono-num text-[11px] text-[#8B5A19]">
              {metrics.warning_risks} warnings
            </span>
          </div>
          <div
            className={`mt-2.5 font-editorial text-[34px] leading-none font-medium ${
              metrics.critical_risks > 0 ? "text-[#D76543]" : "text-[#565E4A]"
            }`}
          >
            <AnimatedNumber value={metrics.critical_risks} />
          </div>
          <p className="mt-2 text-[12px] text-[#53574F]">
            {metrics.critical_risks > 0
              ? "Blocking independent sign-off"
              : "No open critical blockers"}
          </p>
        </div>
      </div>
    </section>
  );
}
