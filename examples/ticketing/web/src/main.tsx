import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { ConfigContext } from "./config/ConfigContext";
import { loadRuntimeConfig } from "./config/runtimeConfig";
import "./styles/global.scss";

// Runtime config comes from the web server (GET /api/config), so one build serves every environment.
void loadRuntimeConfig().then((config) => {
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <ConfigContext.Provider value={config}>
        <App />
      </ConfigContext.Provider>
    </StrictMode>,
  );
});
