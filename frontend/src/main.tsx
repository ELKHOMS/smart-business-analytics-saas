import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";

const root = createRoot(document.getElementById("root")!);

if (import.meta.env.VITE_BROWSER_DEMO === "1") {
  // Static "browser demo" build: the Python backend runs in a Web Worker (see src/demo).
  import("./demo/DemoBoot").then(({ default: DemoBoot }) =>
    root.render(
      <StrictMode>
        <DemoBoot>
          <App />
        </DemoBoot>
      </StrictMode>,
    ),
  );
} else {
  root.render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
