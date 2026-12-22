import { AlertTriangle, KeyRound, UserPlus } from "lucide-react";
import { type FormEvent, useState } from "react";
import { type Access, type Api, ApiError, type UserCreated } from "../../api";
import { Alert, AlertDescription } from "../../components/ui/alert";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { ErrorBox, Page } from "../../parts";
import { Link, useLeaveWarning } from "../../router";
import { BackLink, Section } from "../claims/ClaimPage";
import { AccessFields } from "./AccessFields";
import { clean, inWords } from "./access";

export function NewUserPage({ api }: { api: Api }) {
  const [email, setEmail] = useState("");
  const [access, setAccess] = useState<Access>({ role: "claimant", claim_types: [] });
  const [created, setCreated] = useState<UserCreated>();
  const [wrongEmail, setWrongEmail] = useState<string>();
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(undefined);
    setWrongEmail(undefined);
    setBusy(true);
    try {
      setCreated(await api.createUser({ email: email.trim(), ...clean(access) }));
    } catch (problem) {
      const field =
        problem instanceof ApiError && problem.fields.find((one) => one.field === "email");
      if (field) setWrongEmail("Enter an email address, for example name@example.com.");
      else if (problem instanceof ApiError && problem.code === "EMAIL_IN_USE")
        setWrongEmail("Somebody with this email address already exists.");
      else setError(problem);
    }
    setBusy(false);
  }

  if (created) return <Created created={created} />;
  return (
    <Page title="New user">
      <Section title="Who and what" icon={<UserPlus aria-hidden="true" />}>
        <form className="space-y-5" aria-label="New user" onSubmit={submit} noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="email">Email</Label>
            <Input
              id="email"
              type="email"
              autoComplete="off"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              aria-describedby="email-error"
              aria-invalid={wrongEmail !== undefined}
            />
            <p className="field-error" id="email-error" role="alert">
              {wrongEmail}
            </p>
          </div>
          <AccessFields access={access} change={setAccess} />
          {error !== undefined && <ErrorBox error={error} />}
          <Button type="submit" variant="lime" disabled={busy || !email.trim()}>
            Create user
          </Button>
        </form>
      </Section>
      <BackLink href="/admin/users">Back to the users</BackLink>
    </Page>
  );
}

/** The only moment the password is shown. */
function Created({ created: { user, first_password, access_set } }: { created: UserCreated }) {
  const [noted, setNoted] = useState(false);
  useLeaveWarning(noted ? undefined : "The password is not shown again. Leave this page?");
  return (
    <Page title="User created" description={user.email}>
      {!access_set && (
        <Alert variant="destructive" role="alert" className="mb-6">
          <AlertTriangle aria-hidden="true" />
          <AlertDescription>
            <p>
              The account exists, but the role could not be set. For now this person is a claimant.
              Open the user and set the role again.
            </p>
          </AlertDescription>
        </Alert>
      )}
      <Section title="First password" id="password" icon={<KeyRound aria-hidden="true" />}>
        <p className="mt-0">
          Give this password to the person in a safe way. It is shown only now, and nobody can look
          it up later.
        </p>
        <p>
          <code className="text-lg select-all [overflow-wrap:anywhere]">{first_password}</code>
        </p>
        <p>
          Access: <strong>{inWords(user)}</strong>
        </p>
        <label className="flex cursor-pointer items-center gap-2 text-sm font-medium">
          <input
            type="checkbox"
            className="size-4 accent-primary"
            checked={noted}
            onChange={() => setNoted(!noted)}
          />
          I have noted the password
        </label>
      </Section>
      <p className="mt-6">
        <Button asChild variant="outline">
          <Link href={`/admin/users/${encodeURIComponent(user.user_id)}`}>Open the user</Link>
        </Button>
      </p>
      <BackLink href="/admin/users">Back to the users</BackLink>
    </Page>
  );
}
