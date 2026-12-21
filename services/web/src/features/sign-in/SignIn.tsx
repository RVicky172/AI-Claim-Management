import { ArrowRight, History, ScanText, Upload } from "lucide-react";
import { type FormEvent, type ReactNode, useState } from "react";
import { Alert, AlertDescription } from "../../components/ui/alert";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { Brand, Page } from "../../parts";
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
    <div className="grid min-h-screen grid-rows-[auto_1fr] lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:grid-rows-1">
      <aside className="dark-chrome relative flex flex-col justify-between gap-10 overflow-hidden bg-soot px-6 py-5 text-white sm:px-10 lg:py-12">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-32 -bottom-32 size-[28rem] rounded-full bg-lime/10 blur-3xl"
        />
        <Brand link={false} />
        <div className="relative hidden max-w-md lg:block">
          <p className="m-0 text-4xl leading-[1.1] font-semibold tracking-tight">
            Send a claim in minutes. <span className="text-lime">Follow it to the outcome.</span>
          </p>
          <ul className="mt-10 grid list-none gap-5 p-0">
            <Point icon={<Upload aria-hidden="true" />} title="Up to 3 documents">
              PDF, JPEG or PNG, straight from your device.
            </Point>
            <Point icon={<ScanText aria-hidden="true" />} title="Read for you">
              AI pre-adjudication reads the invoice; clear rules or a person decide.
            </Point>
            <Point icon={<History aria-hidden="true" />} title="Every step in view">
              The status and history of each claim, as it happens.
            </Point>
          </ul>
        </div>
        <p className="relative m-0 hidden font-mono text-xs text-soot-muted lg:block">
          A learning project with fictional data.
        </p>
      </aside>
      <main className="flex items-start justify-center px-4 py-10 sm:px-8 lg:items-center">
        <div className="w-full max-w-sm">
          <Page title="Sign in" description="Use the account you were given.">
            <form className="space-y-5" onSubmit={submit}>
              <div className="space-y-1.5">
                <Label htmlFor="email">Email address</Label>
                <Input id="email" name="email" type="email" autoComplete="username" required />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="password">Password</Label>
                <Input
                  id="password"
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  required
                />
              </div>
              {message && (
                <Alert variant="destructive" role="alert">
                  <AlertDescription>{message}</AlertDescription>
                </Alert>
              )}
              <Button type="submit" size="lg" className="w-full" disabled={busy}>
                {busy ? "Signing in…" : "Sign in"}
                <ArrowRight aria-hidden="true" />
              </Button>
            </form>
          </Page>
        </div>
      </main>
    </div>
  );
}

function Point({ icon, title, children }: { icon: ReactNode; title: string; children: string }) {
  return (
    <li className="flex gap-4">
      <span className="grid size-10 shrink-0 place-items-center rounded-xl border border-soot-line bg-soot-surface text-lime [&_svg]:size-5">
        {icon}
      </span>
      <span>
        <span className="block font-medium">{title}</span>
        <span className="block text-sm text-soot-muted">{children}</span>
      </span>
    </li>
  );
}
