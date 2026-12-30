import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { Spinner } from "../common/feedback";

/** Full-page loader used while the stored session is being verified. */
function SessionLoading() {
  return (
    <div className="flex h-full items-center justify-center text-slate-500">
      <Spinner className="h-6 w-6 text-indigo-600" />
    </div>
  );
}

export function ProtectedRoute() {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "loading") return <SessionLoading />;
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}

export function PublicOnlyRoute() {
  const { status } = useAuth();

  if (status === "loading") return <SessionLoading />;
  if (status === "authenticated") return <Navigate to="/" replace />;
  return <Outlet />;
}
