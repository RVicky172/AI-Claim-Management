import { type FormEvent, useState } from "react";
import { Page } from "../../parts";
import { type Session, WrongSignIn } from "../../session";

export function SignIn({ session }: { session: Session }) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    setBusy(true);
    setMessage("");
    try {
      await session.signIn(String(values.get("email")).trim(), String(values.get("password")));
    } catch (error) {
      setMessage(
        error instanceof WrongSignIn
          ? "The email address or the password is wrong."
          : "Signing in is not possible at the moment. Please try again.",
      );
      setBusy(false);
    }
  }

  return (
    <Page title="Sign in">
      <form className="narrow" onSubmit={submit}>
        <div className="field">
          <label htmlFor="email">Email address</label>
          <input id="email" name="email" type="email" autoComplete="username" required />
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
          />
        </div>
        {message && (
          <p className="error" role="alert">
            {message}
          </p>
        )}
        <button type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </Page>
  );
}
