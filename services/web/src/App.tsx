import { useEffect, useState } from "react";
import type { Api } from "./api";
import { ClaimList } from "./features/claims/ClaimList";
import { ClaimPage } from "./features/claims/ClaimPage";
import { NewClaimPage } from "./features/claims/NewClaimPage";
import { ReviewList } from "./features/reviews/ReviewList";
import { ReviewPage } from "./features/reviews/ReviewPage";
import { SignIn } from "./features/sign-in/SignIn";
import { NotFound } from "./parts";
import { Link, usePath } from "./router";
import type { Role, Session } from "./session";

export function App({ session, api }: { session: Session; api: Api }) {
  const [user, setUser] = useState<{ email: string | undefined }>(); // undefined: not known yet
  const [role, setRole] = useState<Role>("claimant");
  useEffect(() => session.onChange((email) => setUser({ email })), [session]);
  useEffect(() => {
    setRole("claimant");
    if (user?.email) session.role().then(setRole, () => {}); // the link waits; the API decides anyway
  }, [session, user?.email]);

  return (
    <>
      <header>
        <Link href="/" className="brand">
          Claims Reimbursement
        </Link>
        {user?.email && role !== "claimant" && (
          <nav aria-label="Staff">
            <Link href="/reviews">Review claims</Link>
          </nav>
        )}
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
  if (path === "/reviews") return <ReviewList api={api} />;
  const reviewId = /^\/reviews\/([^/]+)$/.exec(path)?.[1];
  if (reviewId) return <ReviewPage key={reviewId} api={api} claimId={reviewId} />;
  const claimId = /^\/claims\/([^/]+)$/.exec(path)?.[1];
  return claimId ? <ClaimPage key={claimId} api={api} claimId={claimId} /> : <NotFound />;
}
