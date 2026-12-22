/** Who is signed in. The only file that knows Firebase. */
import { initializeApp } from "firebase/app";
import {
  browserSessionPersistence,
  connectAuthEmulator,
  initializeAuth,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signOut,
} from "firebase/auth";
import type { Settings } from "./settings";

/** Only for showing links and pages. The API checks every request itself (docs/07 7.3). */
export type Role = "claimant" | "adjudicator" | "admin";
const STAFF: readonly unknown[] = ["adjudicator", "admin"];

export interface Session {
  /** Calls back now and after every change, with the email address or undefined. Returns a function that stops it. */
  onChange(report: (email: string | undefined) => void): () => void;
  signIn(email: string, password: string): Promise<void>;
  signOut(): Promise<void>;
  token(renew: boolean): Promise<string | undefined>;
  /** From the signed-in user's token; anything unknown means claimant. */
  role(): Promise<Role>;
}

/** Wrong password or unknown address. Nobody learns which of the two it was. */
export class WrongSignIn extends Error {}

const WRONG = [
  "auth/invalid-credential",
  "auth/wrong-password",
  "auth/user-not-found",
  "auth/invalid-email",
  "auth/user-disabled",
];

const ENDED = ["auth/user-token-expired", "auth/user-disabled", "auth/invalid-user-token"];

export function firebaseSession(settings: Settings): Session {
  const app = initializeApp({
    apiKey: settings.firebaseApiKey,
    projectId: settings.firebaseProjectId,
  });
  // Kept in this browser tab only: closing it signs out, reloading does not.
  const auth = initializeAuth(app, { persistence: browserSessionPersistence });
  if (settings.firebaseEmulatorUrl) {
    connectAuthEmulator(auth, settings.firebaseEmulatorUrl, { disableWarnings: true });
  }
  return {
    onChange: (report) => onAuthStateChanged(auth, (user) => report(user?.email ?? user?.uid)),
    async signIn(email, password) {
      try {
        await signInWithEmailAndPassword(auth, email, password);
      } catch (error) {
        if (WRONG.includes((error as { code?: string }).code ?? "")) throw new WrongSignIn();
        throw error;
      }
    },
    signOut: () => signOut(auth),
    async token(renew) {
      try {
        return await auth.currentUser?.getIdToken(renew);
      } catch (error) {
        // An admin ended the session: without a token, the API answers 401 and the sign-in page follows.
        if (ENDED.includes((error as { code?: string }).code ?? "")) return undefined;
        throw error;
      }
    },
    async role() {
      const role = (await auth.currentUser?.getIdTokenResult())?.claims.role;
      return STAFF.includes(role) ? (role as Role) : "claimant";
    },
  };
}
