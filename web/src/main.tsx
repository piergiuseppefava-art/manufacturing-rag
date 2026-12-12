import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

// The font ships with the app: no request to Google Fonts, which would
// send each user's IP address to a third party, and the page works offline.
// opsz: the same optical-size and weight axes the page used before.
import "@fontsource-variable/dm-sans/opsz.css";

import { App } from "./app";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
