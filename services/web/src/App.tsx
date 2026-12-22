import { ClipboardCheck, FileText, LogOut, RotateCcw, Users } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import type { Api } from "./api";
import { ROLE_NAME } from "./features/admin/access";
import { FailureList } from "./features/admin/FailureList";
import { FailurePage } from "./features/admin/FailurePage";
import { NewUserPage } from "./features/admin/NewUserPage";
import { UserList } from "./features/admin/UserList";
import { UserPage } from "./features/admin/UserPage";
import { ClaimList } from "./features/claims/ClaimList";
import { ClaimPage } from "./features/claims/ClaimPage";
import { NewClaimPage } from "./features/claims/NewClaimPage";
import { ReviewList } from "./features/reviews/ReviewList";
import { ReviewPage } from "./features/reviews/ReviewPage";
import { SignIn } from "./features/sign-in/SignIn";
import { cn } from "./lib/utils";
import { Brand, Loading, NotFound, Page } from "./parts";
import { GoTo, Link, usePath } from "./router";
import type { Role, Session } from "./session";

export function App({ session, api }: { session: Session; api: Api }) {
  const [user, setUser] = useState<{ email: string | undefined }>(); // undefined: not known yet
  const [role, setRole] = useState<Role>(); // undefined: not known yet
  const path = usePath();
  useEffect(() => session.onChange((email) => setUser({ email })), [session]);
  useEffect(() => {
    setRole(undefined);
    // Links and buttons wait for the role; the API decides anyway.
    if (user?.email) session.role().then(setRole, () => setRole("claimant"));
  }, [session, user?.email]);
  const area = ["/reviews", "/admin/users", "/admin/failures"].find((start) =>
    path.startsWith(start),
  );

  if (!user) {
    return (
      <main className="grid min-h-screen place-items-center">
        <Loading />
      </main>
    );
  }
  if (!user.email) return <SignIn session={session} />;
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[16.5rem_minmax(0,1fr)] lg:bg-[linear-gradient(to_right,var(--soot)_16.5rem,transparent_16.5rem)]">
      <header className="dark-chrome sticky top-0 z-20 bg-soot text-white lg:h-screen">
        <div className="flex h-full flex-wrap items-center gap-x-3 gap-y-3 px-4 py-3 lg:flex-col lg:flex-nowrap lg:items-stretch lg:gap-8 lg:py-6">
          <Brand />
          <nav
            aria-label="Main"
            className="order-3 -mx-1 flex w-full gap-1 overflow-x-auto px-1 lg:order-2 lg:flex-col"
          >
            <p className="hidden px-3 pb-1 font-mono text-[11px] tracking-widest text-soot-muted uppercase lg:block">
              Workspace
            </p>
            {role === "claimant" && (
              <NavLink href="/" current={!area} icon={<FileText aria-hidden="true" />}>
                My claims
              </NavLink>
            )}
            {role && role !== "claimant" && (
              <NavLink
                href="/reviews"
                current={area === "/reviews"}
                icon={<ClipboardCheck aria-hidden="true" />}
              >
                Review claims
              </NavLink>
            )}
            {role === "admin" && (
              <>
                <NavLink
                  href="/admin/users"
                  current={area === "/admin/users"}
                  icon={<Users aria-hidden="true" />}
                >
                  Users
                </NavLink>
                <NavLink
                  href="/admin/failures"
                  current={area === "/admin/failures"}
                  icon={<RotateCcw aria-hidden="true" />}
                >
                  Failed events
                </NavLink>
              </>
            )}
          </nav>
          <div className="order-2 ml-auto flex items-center gap-3 lg:order-3 lg:mt-auto lg:ml-0 lg:block lg:rounded-xl lg:border lg:border-soot-line lg:bg-soot-surface lg:p-3">
            <div className="flex min-w-0 items-center gap-3">
              <span
                aria-hidden="true"
                className="hidden size-9 shrink-0 place-items-center rounded-full bg-lime font-semibold text-soot uppercase lg:grid"
              >
                {user.email.charAt(0)}
              </span>
              <div className="hidden min-w-0 lg:block">
                <p className="m-0 truncate text-sm font-medium" title={user.email}>
                  {user.email}
                </p>
                <p className="m-0 text-xs text-soot-muted">{role && ROLE_NAME[role]}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => session.signOut()}
              className="inline-flex h-9 cursor-pointer items-center justify-center gap-2 rounded-lg border border-soot-line px-3 text-sm font-medium text-white transition-colors hover:bg-white/10 active:translate-y-px lg:mt-3 lg:w-full [&_svg]:size-4"
            >
              <LogOut aria-hidden="true" />
              Sign out
            </button>
          </div>
        </div>
      </header>
      <main
        className={cn(
          "mx-auto w-full px-4 pt-8 pb-16 sm:px-8 lg:pt-12",
          area ? "max-w-6xl" : "max-w-4xl",
        )}
      >
        <Content key={user.email} api={api} role={role} />
      </main>
    </div>
  );
}

function NavLink(props: { href: string; current: boolean; icon: ReactNode; children: string }) {
  return (
    <Link
      href={props.href}
      aria-current={props.current ? "page" : undefined}
      className={cn(
        "relative flex shrink-0 items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium no-underline transition-colors hover:no-underline [&_svg]:size-[18px]",
        props.current
          ? "bg-soot-surface text-white lg:before:absolute lg:before:top-2 lg:before:bottom-2 lg:before:-left-1 lg:before:w-1 lg:before:rounded-full lg:before:bg-lime [&_svg]:text-lime"
          : "text-soot-muted hover:bg-white/5 hover:text-white",
      )}
    >
      {props.icon}
      {props.children}
    </Link>
  );
}

function ClaimantsOnly() {
  return (
    <Page title="New claim">
      <p>Only claimants can create claims. Adjudicators and admins cannot.</p>
    </Page>
  );
}

/** Convenience only: the API refuses everybody else anyway. */
function AdminPages({ api, path }: { api: Api; path: string }) {
  if (path === "/admin/users") return <UserList api={api} />;
  if (path === "/admin/users/new") return <NewUserPage api={api} />;
  if (path === "/admin/failures") return <FailureList api={api} />;
  const [, area, id] = /^\/admin\/(users|failures)\/([^/]+)$/.exec(path) ?? [];
  if (area === "users" && id)
    return <UserPage key={id} api={api} userId={decodeURIComponent(id)} />;
  if (area === "failures" && id) return <FailurePage key={id} api={api} failureId={id} />;
  return <NotFound />;
}

function NoAccess() {
  return (
    <Page title="No access">
      <p>You do not have access to this.</p>
    </Page>
  );
}

function Content({ api, role }: { api: Api; role: Role | undefined }) {
  const path = usePath();
  if (path === "/") {
    if (!role) return <Loading />;
    return role === "claimant" ? <ClaimList api={api} /> : <GoTo path="/reviews" />;
  }
  if (path === "/claims/new") {
    if (!role) return <Loading />;
    return role === "claimant" ? <NewClaimPage api={api} /> : <ClaimantsOnly />;
  }
  if (path.startsWith("/admin/")) {
    if (!role) return <Loading />;
    return role === "admin" ? <AdminPages api={api} path={path} /> : <NoAccess />;
  }
  if (path === "/reviews") return <ReviewList api={api} />;
  const reviewId = /^\/reviews\/([^/]+)$/.exec(path)?.[1];
  if (reviewId) return <ReviewPage key={reviewId} api={api} claimId={reviewId} />;
  const claimId = /^\/claims\/([^/]+)$/.exec(path)?.[1];
  if (!claimId) return <NotFound />;
  if (!role) return <Loading />;
  return role === "claimant" ? (
    <ClaimPage key={claimId} api={api} claimId={claimId} />
  ) : (
    <GoTo path={`/reviews/${claimId}`} />
  );
}
