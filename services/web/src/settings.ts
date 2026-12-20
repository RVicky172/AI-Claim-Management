/** Given when the container starts, so one image works everywhere. Everything here is public. */
export interface Settings {
  apiUrl: string;
  firebaseApiKey: string;
  firebaseProjectId: string;
  /** Empty on Google Cloud. */
  firebaseEmulatorUrl: string;
}

export async function loadSettings(): Promise<Settings> {
  const response = await fetch("/config.json");
  if (!response.ok) throw new Error("The settings could not be loaded");
  return response.json();
}
