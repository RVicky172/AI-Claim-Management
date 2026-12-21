import { initializeAuth, signInWithEmailAndPassword } from "firebase/auth";
import { expect, test, vi } from "vitest";
import { firebaseSession, WrongSignIn } from "./session";

vi.mock("firebase/app", () => ({ initializeApp: () => "app" }));
vi.mock("firebase/auth", () => ({
  browserSessionPersistence: "this tab only",
  initializeAuth: vi.fn(() => ({ currentUser: null })),
  signInWithEmailAndPassword: vi.fn(),
}));

const settings = {
  apiUrl: "",
  firebaseApiKey: "k",
  firebaseProjectId: "p",
  firebaseEmulatorUrl: "",
};

test("the session lives in the browser tab only", () => {
  firebaseSession(settings);
  expect(initializeAuth).toHaveBeenCalledWith("app", { persistence: "this tab only" });
});

test.each(["auth/wrong-password", "auth/user-not-found", "auth/invalid-credential"])(
  "%s is the same error",
  async (code) => {
    vi.mocked(signInWithEmailAndPassword).mockRejectedValue({ code });
    const session = firebaseSession(settings);
    await expect(session.signIn("a@example.com", "x")).rejects.toBeInstanceOf(WrongSignIn);
  },
);

test.each([
  [{ role: "adjudicator" }, "adjudicator"],
  [{ role: "admin" }, "admin"],
  [{ role: "claimant" }, "claimant"],
  [{ role: "root" }, "claimant"],
  [{ role: ["admin"] }, "claimant"],
  [{}, "claimant"],
])("the role %j from the token is shown as %s", async (claims, role) => {
  const getIdTokenResult = vi.fn(async () => ({ claims }));
  vi.mocked(initializeAuth).mockReturnValueOnce({ currentUser: { getIdTokenResult } } as never);
  expect(await firebaseSession(settings).role()).toBe(role);
});

test("nobody signed in is a claimant", async () => {
  vi.mocked(initializeAuth).mockReturnValueOnce({ currentUser: null } as never);
  expect(await firebaseSession(settings).role()).toBe("claimant");
});
