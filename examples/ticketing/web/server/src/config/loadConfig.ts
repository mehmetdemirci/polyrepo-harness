import fs from "node:fs";
import path from "node:path";

/** Server-only settings: never sent to the browser. */
export interface ServerSettings {
  /** Base URL of the API gateway, e.g. http://localhost:8000. */
  gatewayUrl: string;
  /** Timeout of each upstream call made by the overview endpoint. */
  upstreamTimeoutMs: number;
}

/** Settings the SPA reads at runtime from GET /api/config. */
export interface PublicConfig {
  appName: string;
  environment: string;
  maxTicketsPerBooking: number;
}

export interface RuntimeConfig {
  server: ServerSettings;
  public: PublicConfig;
}

export const APP_ENV_VARIABLE = "APP_ENV";
export const DEFAULT_APP_ENV = "dev";
const APP_ENV_PATTERN = /^[a-z][a-z0-9-]*$/;

export function configPath(configDir: string, appEnv: string): string {
  return path.join(configDir, `config.${appEnv}.json`);
}

/**
 * Reads config/config.<appEnv>.json. One image serves every environment: APP_ENV picks the file at
 * startup. Throws with the file name on a missing file, bad JSON or a missing or mistyped key, so the
 * server fails at boot instead of on the first request.
 */
export function loadConfig(configDir: string, appEnv: string): RuntimeConfig {
  if (!APP_ENV_PATTERN.test(appEnv)) throw new Error(`${APP_ENV_VARIABLE} '${appEnv}' is not a valid environment name`);
  const file = configPath(configDir, appEnv);
  if (!fs.existsSync(file)) throw new Error(`config file not found: ${file}`);

  let raw: unknown;
  try {
    raw = JSON.parse(fs.readFileSync(file, "utf-8"));
  } catch (err) {
    throw new Error(`config file is not valid JSON: ${file}: ${(err as Error).message}`);
  }
  return validate(raw, file);
}

function validate(raw: unknown, file: string): RuntimeConfig {
  const fail = (key: string, expected: string): never => {
    throw new Error(`config ${file}: '${key}' must be ${expected}`);
  };
  const section = (key: string): Record<string, unknown> => {
    const value = (raw as Record<string, unknown> | null)?.[key];
    return value && typeof value === "object" ? (value as Record<string, unknown>) : fail(key, "an object");
  };
  const text = (obj: Record<string, unknown>, key: string): string =>
    typeof obj[key] === "string" && obj[key] !== "" ? (obj[key] as string) : fail(key, "a non-empty string");
  const positive = (obj: Record<string, unknown>, key: string): number =>
    Number.isInteger(obj[key]) && (obj[key] as number) > 0 ? (obj[key] as number) : fail(key, "a positive integer");

  const server = section("server");
  const pub = section("public");
  return {
    server: { gatewayUrl: text(server, "gatewayUrl"), upstreamTimeoutMs: positive(server, "upstreamTimeoutMs") },
    public: {
      appName: text(pub, "appName"),
      environment: text(pub, "environment"),
      maxTicketsPerBooking: positive(pub, "maxTicketsPerBooking"),
    },
  };
}
