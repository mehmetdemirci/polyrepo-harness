import { createContext, useContext } from "react";
import { FALLBACK_CONFIG, type RuntimeConfig } from "./runtimeConfig";

export const ConfigContext = createContext<RuntimeConfig>(FALLBACK_CONFIG);

export const useConfig = () => useContext(ConfigContext);
