import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { Menu, Sparkles } from "lucide-react";
import { SidebarContent } from "./Sidebar";

export function AppShell() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const location = useLocation();
  // The chat page manages its own scrolling layout, so it gets no outer padding.
  const isChat = location.pathname.startsWith("/chat");

  return (
    <div className="flex h-dvh bg-slate-50">
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 lg:block">
        <SidebarContent />
      </aside>

      {drawerOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setDrawerOpen(false)} aria-hidden="true" />
          <aside className="relative h-full w-72 max-w-[85vw] shadow-xl">
            <SidebarContent onNavigate={() => setDrawerOpen(false)} onClose={() => setDrawerOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center gap-3 border-b border-slate-200 bg-white px-4 lg:hidden">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="rounded-md p-2 text-slate-600 hover:bg-slate-100"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="flex items-center gap-2 text-sm font-semibold">
            <Sparkles className="h-4 w-4 text-indigo-600" aria-hidden="true" />
            DocChat
          </span>
        </header>

        <main className={`min-h-0 flex-1 ${isChat ? "overflow-hidden" : "overflow-y-auto"}`}>
          {isChat ? (
            <Outlet />
          ) : (
            <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
              <Outlet />
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
