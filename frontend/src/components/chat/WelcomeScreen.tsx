import { Link } from "react-router-dom";
import { MessageSquarePlus, Sparkles } from "lucide-react";
import { Button, buttonClass } from "../common/Button";

export function WelcomeScreen({ hasReadyDocuments, onNewChat }: { hasReadyDocuments: boolean; onNewChat: () => void }) {
  return (
    <div className="mx-auto flex h-full max-w-xl flex-col items-center justify-center px-6 text-center">
      <span className="mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-sm">
        <Sparkles className="h-7 w-7" aria-hidden="true" />
      </span>
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Ask your documents anything</h1>
      <p className="mt-2 text-sm text-slate-500">
        {hasReadyDocuments
          ? "Pick a processed document and start a conversation. Each answer shows the passages it was based on."
          : "Upload a PDF or TXT file and wait for processing to finish. Then you can start chatting with it."}
      </p>
      <div className="mt-6">
        {hasReadyDocuments ? (
          <Button onClick={onNewChat} icon={<MessageSquarePlus className="h-4 w-4" />}>
            New chat
          </Button>
        ) : (
          <Link to="/documents" className={buttonClass("secondary")}>
            Go to documents
          </Link>
        )}
      </div>
    </div>
  );
}
