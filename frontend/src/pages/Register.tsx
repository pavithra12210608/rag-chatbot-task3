import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Mail } from "lucide-react";
import { AuthLayout } from "../components/layout/AuthLayout";
import { PasswordField, TextField } from "../components/common/Field";
import { Button } from "../components/common/Button";
import { Alert } from "../components/common/feedback";
import { register } from "../services/auth";
import { ApiError } from "../services/http";
import { isValidEmail, passwordProblem } from "../utils/validation";

type Errors = Partial<Record<"name" | "email" | "password" | "confirm", string>>;

export default function Register() {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function validate(): Errors {
    const next: Errors = {};
    const trimmedName = name.trim();
    if (trimmedName.length < 1) next.name = "Enter your name.";
    else if (trimmedName.length > 100) next.name = "Use at most 100 characters.";
    if (!isValidEmail(email)) next.email = "Enter a valid email address.";
    const problem = passwordProblem(password);
    if (problem) next.password = problem;
    if (confirm !== password) next.confirm = "Passwords do not match.";
    return next;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setFormError(null);
    const nextErrors = validate();
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setSubmitting(true);
    try {
      await register({ name: name.trim(), email: email.trim(), password });
      navigate("/login", {
        replace: true,
        state: { message: "Account created. Sign in to continue." },
      });
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        setErrors((current) => ({ ...current, email: error.message }));
      } else {
        setFormError(error instanceof ApiError ? error.message : "Registration failed. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Create your account" subtitle="Upload documents and chat with them in seconds.">
      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {formError && <Alert tone="error">{formError}</Alert>}

        <TextField
          label="Full name"
          autoComplete="name"
          placeholder="Ada Lovelace"
          value={name}
          onChange={(event) => setName(event.target.value)}
          error={errors.name}
          autoFocus
        />

        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          placeholder="you@company.com"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={errors.email}
          icon={<Mail className="h-4 w-4" />}
        />

        <PasswordField
          label="Password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={errors.password}
          hint={errors.password ? undefined : "At least 8 characters."}
        />

        <PasswordField
          label="Confirm password"
          autoComplete="new-password"
          value={confirm}
          onChange={(event) => setConfirm(event.target.value)}
          error={errors.confirm}
        />

        <Button type="submit" className="w-full" loading={submitting}>
          {submitting ? "Creating account…" : "Create account"}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-slate-500">
        Already have an account?{" "}
        <Link to="/login" className="font-medium text-indigo-600 hover:text-indigo-700">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
