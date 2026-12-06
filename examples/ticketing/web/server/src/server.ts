import path from "node:path";
import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";
import { APP_ENV_VARIABLE, DEFAULT_APP_ENV, loadConfig } from "./config/loadConfig.js";

const here = path.dirname(fileURLToPath(import.meta.url));

// APP_ENV picks server/config/config.<APP_ENV>.json; the same image runs in every environment.
const appEnv = process.env[APP_ENV_VARIABLE] ?? DEFAULT_APP_ENV;
const configDir = process.env.CONFIG_DIR ?? path.resolve(here, "../config");
let config;
try {
  config = loadConfig(configDir, appEnv);
} catch (err) {
  console.error(JSON.stringify({ msg: "invalid configuration", appEnv, error: (err as Error).message }));
  process.exit(1);
}

const port = Number(process.env.PORT ?? 3000);
const staticDir = process.env.STATIC_DIR ?? path.resolve(here, "../../dist");

const app = createApp({ ...config.server, publicConfig: config.public, staticDir });
const server = app.listen(port, () => {
  console.log(JSON.stringify({ msg: "web server listening", port, appEnv, gatewayUrl: config.server.gatewayUrl, staticDir }));
});

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.on(signal, () => {
    server.close(() => process.exit(0));
    setTimeout(() => process.exit(0), 5_000).unref();
  });
}
