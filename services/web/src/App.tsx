import { useEffect, useState } from "react";
import type { Api } from "./api";
import { ClaimList } from "./features/claims/ClaimList";
import { ClaimPage } from "./features/claims/ClaimPage";
import { NewClaimPage } from "./features/claims/NewClaimPage";
import { SignIn } from "./features/sign-in/SignIn";
import { NotFound } from "./parts";
import { Link, usePath } from "./router";
import type { Session } from "./session";

export function App({ session, api }: { session: Session; api: Api }) {
  const [user, setUser] = useState<{ email: string | undefined }>(); // undefined: not known yet
  useEffect(() => session.onChange((email) => setUser({ email })), [session]);

  return (
    <>
      <header>
        <Link href="/" className="brand">
          Claims Reimbursement
        </Link>
        {user?.email && (
          <div className="user">
            <span>{user.email}</span>
            <button type="button" className="plain" onClick={() => session.signOut()}>
              Sign out
            </button>
          </div>
        )}
      </header>
      <main>
        {!user && <p>Loading…</p>}
        {user && !user.email && <SignIn session={session} />}
        {user?.email && <Content key={user.email} api={api} />}
      </main>
    </>
  );
}

function Content({ api }: { api: Api }) {
  const path = usePath();
  if (path === "/") return <ClaimList api={api} />;
  if (path === "/claims/new") return <NewClaimPage api={api} />;
  const claimId = /^\/claims\/([^/]+)$/.exec(path)?.[1];
  return claimId ? <ClaimPage key={claimId} api={api} claimId={claimId} /> : <NotFound />;
}
