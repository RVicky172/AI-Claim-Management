import { History as HistoryIcon, KeyRound } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { type Access, type Api, ApiError, type UserDetails } from "../../api";
import { Button } from "../../components/ui/button";
import { ErrorBox, Loading, moment, NotFound, Page } from "../../parts";
import { BackLink, Section } from "../claims/ClaimPage";
import { AccessFields } from "./AccessFields";
import { clean, effect, inWords, same } from "./access";

export function UserPage({ api, userId }: { api: Api; userId: string }) {
  const [user, setUser] = useState<UserDetails>();
  const [error, setError] = useState<unknown>();
  const [notice, setNotice] = useState<string>();

  const load = useCallback(() => {
    setError(undefined);
    api.getUser(userId).then(setUser, setError);
  }, [api, userId]);
  useEffect(load, [load]);

  if (error instanceof ApiError && error.status === 404) return <NotFound />;
  return (
    <Page title="User" description={user && (user.email ?? user.user_id)}>
      {/* There from the start, so that screen readers watch it. */}
      <p role="status" className="announcement m-0 font-medium">
        {notice}
      </p>
      {error !== undefined && (
        <ErrorBox error={error}>
          <Button onClick={load}>Try again</Button>
        </ErrorBox>
      )}
      {!user && error === undefined && <Loading />}
      {user && (
        <div className="space-y-6">
          <Section title="Access" id="access" icon={<KeyRound aria-hidden="true" />}>
            <p className="mt-0 mb-4">
              Now: <strong>{inWords(user)}</strong>
            </p>
            {user.own ? (
              <p className="m-0 text-muted-foreground">
                You cannot change your own access. Another admin can.
              </p>
            ) : (
              <AccessForm
                // A new form after each change, also after one that somebody else made.
                key={inWords(user) + user.changes.length}
                api={api}
                user={user}
                done={(after) => {
                  setUser(after);
                  setNotice(`Saved. ${after.email ?? "This user"} is now ${inWords(after)}.`);
                }}
                changed={() => {
                  setNotice("Somebody else has just changed this. These are the new values.");
                  load();
                }}
              />
            )}
          </Section>
          <Section title="Changes" id="changes" icon={<HistoryIcon aria-hidden="true" />}>
            {user.changes.length === 0 ? (
              <p className="m-0">No changes were made on this page.</p>
            ) : (
              <ul className="m-0 list-none space-y-3 p-0" aria-labelledby="changes">
                {user.changes.map((change) => (
                  <li key={change.at}>
                    {change.old ? (
                      <>
                        {inWords(change.old)} → <strong>{inWords(change.new)}</strong>
                      </>
                    ) : (
                      <>
                        Created as <strong>{inWords(change.new)}</strong>
                      </>
                    )}
                    <span className="block text-sm text-muted-foreground">
                      {moment(change.at)} by {change.changed_by}
                    </span>
                    {change.status === "FAILED" && (
                      <span className="block text-sm font-medium">This change failed.</span>
                    )}
                    {change.status === "STARTED" && (
                      <span className="block text-sm font-medium">
                        Not confirmed. Save the access again to be sure.
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </div>
      )}
      <BackLink href="/admin/users">Back to the users</BackLink>
    </Page>
  );
}

/** Two steps: choose, then confirm with old and new side by side. */
function AccessForm(props: {
  api: Api;
  user: UserDetails;
  done: (user: UserDetails) => void;
  changed: () => void;
}) {
  const { api, user } = props;
  const now = clean(user);
  const [access, setAccess] = useState<Access>(now);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);
  const wanted = clean(access);
  const unconfirmed = user.changes[0]?.status === "STARTED";

  async function save() {
    setBusy(true);
    setError(undefined);
    try {
      props.done(await api.changeAccess(user.user_id, { ...wanted, expected: now }));
    } catch (problem) {
      if (problem instanceof ApiError && problem.code === "ACCESS_CHANGED") props.changed();
      setError(problem);
      setBusy(false);
    }
  }

  return (
    <form
      className="space-y-5"
      aria-label="Change access"
      onSubmit={(event) => {
        event.preventDefault();
        if (confirming) save();
        else setConfirming(true);
      }}
    >
      {confirming ? (
        <>
          <dl className="details">
            <dt>Before</dt>
            <dd>{inWords(now)}</dd>
            <dt>After</dt>
            <dd className="font-semibold">{inWords(wanted)}</dd>
          </dl>
          <p className="mt-0 mb-5">{effect(now, wanted)}</p>
        </>
      ) : (
        <AccessFields access={access} change={setAccess} />
      )}
      {error !== undefined && <ErrorBox error={error} />}
      <div className="flex flex-wrap gap-2">
        {confirming ? (
          <>
            <Button key="save" type="submit" variant="lime" autoFocus disabled={busy}>
              Yes, change access
            </Button>
            <Button
              key="back"
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => {
                setConfirming(false);
                setError(undefined);
              }}
            >
              Go back
            </Button>
          </>
        ) : (
          <Button key="next" type="submit" disabled={same(access, now) && !unconfirmed}>
            Continue
          </Button>
        )}
      </div>
    </form>
  );
}
