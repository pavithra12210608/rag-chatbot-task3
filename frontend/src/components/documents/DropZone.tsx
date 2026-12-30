import { useState, type DragEvent } from "react";
import { UploadCloud } from "lucide-react";
import { ACCEPTED_EXTENSIONS } from "../../services/documents";

interface DropZoneProps {
  disabled?: boolean;
  onFiles: (files: File[]) => void;
}

export function DropZone({ disabled = false, onFiles }: DropZoneProps) {
  const [dragging, setDragging] = useState(false);

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (disabled) return;
    const files = Array.from(event.dataTransfer.files);
    if (files.length > 0) onFiles(files);
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
        dragging ? "border-indigo-500 bg-indigo-50" : "border-slate-300 bg-white"
      } ${disabled ? "opacity-60" : ""}`}
    >
      <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
        <UploadCloud className="h-6 w-6" aria-hidden="true" />
      </span>
      <p className="text-sm font-medium text-slate-900">Drag and drop your files here</p>
      <p className="mt-1 text-xs text-slate-500">PDF or TXT, up to 25 MB each</p>
      <label
        className={`mt-5 inline-flex h-9 cursor-pointer items-center rounded-lg bg-indigo-600 px-4 text-sm font-medium text-white hover:bg-indigo-700 focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-indigo-500 ${
          disabled ? "pointer-events-none opacity-60" : ""
        }`}
      >
        Browse files
        <input
          type="file"
          multiple
          accept={ACCEPTED_EXTENSIONS.join(",")}
          className="sr-only"
          disabled={disabled}
          onChange={(event) => {
            const files = Array.from(event.target.files ?? []);
            event.target.value = "";
            if (files.length > 0) onFiles(files);
          }}
        />
      </label>
    </div>
  );
}
