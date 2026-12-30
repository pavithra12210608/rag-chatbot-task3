import { BookOpen, ChevronDown } from "lucide-react";
import type { Source } from "../../types/api";

export function SourcesPanel({ sources }: { sources: Source[] }) {
  if (sources.length === 0) return null;

  return (
    <details className="group mt-3 rounded-lg border border-slate-200 bg-slate-50 text-sm">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-3 py-2 font-medium text-slate-700 hover:text-slate-900 [&::-webkit-details-marker]:hidden">
        <span className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-indigo-600" aria-hidden="true" />
          Sources ({sources.length})
        </span>
        <ChevronDown className="h-4 w-4 transition-transform group-open:rotate-180" aria-hidden="true" />
      </summary>
      <ul className="divide-y divide-slate-200 border-t border-slate-200">
        {sources.map((source, index) => (
          <li key={`${source.filename}-${source.chunk_index}-${index}`} className="px-3 py-2.5">
            <p className="truncate font-medium text-slate-800" title={source.filename}>{source.filename}</p>
            <p className="mt-0.5 flex flex-wrap gap-x-3 text-xs text-slate-500">
              <span>Chunk {source.chunk_index}</span>
              {source.page !== null && <span>Page {source.page}</span>}
              <span title="Lower values mean the passage is closer to the question.">
                Distance {source.distance.toFixed(3)}
              </span>
            </p>
          </li>
        ))}
      </ul>
    </details>
  );
}
