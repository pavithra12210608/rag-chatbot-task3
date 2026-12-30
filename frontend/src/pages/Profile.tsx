import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Camera, Save, ShieldCheck } from "lucide-react";
import { PageHeader } from "../components/common/PageHeader";
import { Button } from "../components/common/Button";
import { PasswordField, TextField } from "../components/common/Field";
import { Alert } from "../components/common/feedback";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { changePassword, updateProfile, uploadProfilePicture } from "../services/auth";
import { ApiError } from "../services/http";
import { initialsOf } from "../utils/format";
import { passwordProblem, validateProfilePicture } from "../utils/validation";

export default function Profile() {
  const { user, updateUser } = useAuth();
  const { notify } = useToast();

  return (
    <>
      <PageHeader title="Profile" description="Manage your account details and password." />
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <ProfileSection
            name={user?.name ?? ""}
            onSaved={(name) => {
              if (user) updateUser({ ...user, name });
              notify("success", "Profile updated.");
            }}
          />
          <PasswordSection onChanged={() => notify("success", "Password updated.")} />
        </div>
        <div className="space-y-6">
          <AccountCard />
          <PictureSection onUploaded={() => notify("success", "Profile picture uploaded.")} />
        </div>
      </div>
    </>
  );
}

function Card({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-base font-semibold text-slate-900">{title}</h2>
      {description && <p className="mt-1 text-sm text-slate-500">{description}</p>}
      <div className="mt-5">{children}</div>
    </section>
  );
}

function ProfileSection({ name, onSaved }: { name: string; onSaved: (name: string) => void }) {
  const [value, setValue] = useState(name);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => setValue(name), [name]);

  async function save(event: FormEvent) {
    event.preventDefault();
    const trimmed = value.trim();
    if (!trimmed) return setError("Enter your name.");
    if (trimmed.length > 100) return setError("Use at most 100 characters.");
    setError(null);
    setSaving(true);
    try {
      const updated = await updateProfile({ name: trimmed });
      onSaved(updated.name);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save your profile.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card title="Personal information" description="The name shown across the app.">
      <form onSubmit={save} className="space-y-4" noValidate>
        {error && <Alert tone="error">{error}</Alert>}
        <TextField label="Full name" value={value} onChange={(event) => setValue(event.target.value)} autoComplete="name" />
        <div className="flex justify-end">
          <Button type="submit" loading={saving} disabled={value.trim() === name.trim()} icon={<Save className="h-4 w-4" />}>
            Save changes
          </Button>
        </div>
      </form>
    </Card>
  );
}

function PasswordSection({ onChanged }: { onChanged: () => void }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<{ current?: string; next?: string; confirm?: string }>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFormError(null);

    const nextErrors: typeof errors = {};
    if (!current) nextErrors.current = "Enter your current password.";
    const problem = passwordProblem(next);
    if (problem) nextErrors.next = problem;
    else if (next === current) nextErrors.next = "Choose a password different from the current one.";
    if (confirm !== next) nextErrors.confirm = "Passwords do not match.";
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setSaving(true);
    try {
      await changePassword({ current_password: current, new_password: next });
      setCurrent("");
      setNext("");
      setConfirm("");
      onChanged();
    } catch (err) {
      if (err instanceof ApiError && err.message.toLowerCase().includes("current password")) {
        setErrors({ current: err.message });
      } else {
        setFormError(err instanceof ApiError ? err.message : "Could not change your password.");
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card title="Password" description="Use at least 8 characters.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        {formError && <Alert tone="error">{formError}</Alert>}
        <PasswordField label="Current password" value={current} onChange={(e) => setCurrent(e.target.value)} error={errors.current} autoComplete="current-password" />
        <PasswordField label="New password" value={next} onChange={(e) => setNext(e.target.value)} error={errors.next} autoComplete="new-password" />
        <PasswordField label="Confirm new password" value={confirm} onChange={(e) => setConfirm(e.target.value)} error={errors.confirm} autoComplete="new-password" />
        <div className="flex justify-end">
          <Button type="submit" loading={saving}>Update password</Button>
        </div>
      </form>
    </Card>
  );
}

function AccountCard() {
  const { user } = useAuth();
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex items-center gap-4">
        <span className="flex h-14 w-14 items-center justify-center rounded-full bg-indigo-100 text-lg font-semibold text-indigo-700">
          {initialsOf(user?.name ?? "")}
        </span>
        <div className="min-w-0">
          <p className="truncate font-medium text-slate-900">{user?.name}</p>
          <p className="truncate text-sm text-slate-500">{user?.email}</p>
        </div>
      </div>
      <p className="mt-4 flex items-center gap-2 text-xs text-slate-500">
        <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
        Signed in securely. Your session ends automatically after 30 minutes of inactivity.
      </p>
    </section>
  );
}

function PictureSection({ onUploaded }: { onUploaded: () => void }) {
  const [preview, setPreview] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview);
  }, [preview]);

  function choose(selected: File | undefined) {
    setError(null);
    if (!selected) return;
    const problem = validateProfilePicture(selected);
    if (problem) {
      setError(problem);
      setFile(null);
      return;
    }
    setFile(selected);
    setPreview(URL.createObjectURL(selected));
  }

  async function upload() {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await uploadProfilePicture(file);
      onUploaded();
      setFile(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed. Please try again.");
    } finally {
      setUploading(false);
    }
  }

  return (
    <Card title="Profile picture" description="JPEG, PNG or WebP, up to 2 MB.">
      <div className="space-y-4">
        {error && <Alert tone="error">{error}</Alert>}
        <div className="flex items-center gap-4">
          {preview ? (
            <img src={preview} alt="Selected profile picture preview" className="h-16 w-16 rounded-full object-cover ring-1 ring-slate-200" />
          ) : (
            <span className="flex h-16 w-16 items-center justify-center rounded-full bg-slate-100 text-slate-400">
              <Camera className="h-6 w-6" aria-hidden="true" />
            </span>
          )}
          <label className="inline-flex h-9 cursor-pointer items-center rounded-lg border border-slate-300 bg-white px-3 text-sm font-medium text-slate-700 hover:bg-slate-50">
            Choose image
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="sr-only"
              onChange={(event) => {
                choose(event.target.files?.[0]);
                event.target.value = "";
              }}
            />
          </label>
        </div>
        <p className="text-xs text-slate-500">
          The server stores your picture. The API does not provide an image address yet, so the preview only shows the image you selected here.
        </p>
        <div className="flex justify-end">
          <Button onClick={upload} disabled={!file} loading={uploading}>Upload picture</Button>
        </div>
      </div>
    </Card>
  );
}
