export type ChatMode = "stream" | "standard";

export function ModeToggle({ mode, onChange, disabled }: { mode: ChatMode; onChange: (mode: ChatMode) => void; disabled?: boolean }) {
  const options: { value: ChatMode; label: string; hint: string }[] = [
    { value: "stream", label: "Streaming", hint: "Show the answer as it is written" },
    { value: "standard", label: "Standard", hint: "Show the full answer at once" },
  ];

  return (
    <div role="radiogroup" aria-label="Response mode" className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5">
      {options.map((option) => {
        const active = mode === option.value;
        return (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={active}
            title={option.hint}
            disabled={disabled}
            onClick={() => onChange(option.value)}
            className={`rounded-md px-3 py-1 text-xs font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
              active ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"
            }`}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
