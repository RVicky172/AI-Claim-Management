import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { createApi } from "./api";
import { firebaseSession } from "./session";
import { loadSettings } from "./settings";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("index.html has no #root element");
loadSettings().then(
  (settings) => {
    const session = firebaseSession(settings);
    createRoot(root).render(
      <StrictMode>
        <App session={session} api={createApi(settings.apiUrl, session)} />
      </StrictMode>,
    );
  },
  () => {
    root.textContent = "The website could not start. Please reload the page.";
  },
);
