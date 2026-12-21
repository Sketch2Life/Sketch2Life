// Self-hosted, Vietnamese-capable faces for the slide editor (latin + vietnamese subsets only).
// Imported by the lazy canvas chunk so the main bundle does not grow.
import "@fontsource/be-vietnam-pro/latin-400.css";
import "@fontsource/be-vietnam-pro/latin-600.css";
import "@fontsource/be-vietnam-pro/latin-700.css";
import "@fontsource/be-vietnam-pro/vietnamese-400.css";
import "@fontsource/be-vietnam-pro/vietnamese-600.css";
import "@fontsource/be-vietnam-pro/vietnamese-700.css";
import "@fontsource/baloo-2/latin-400.css";
import "@fontsource/baloo-2/latin-600.css";
import "@fontsource/baloo-2/latin-700.css";
import "@fontsource/baloo-2/vietnamese-400.css";
import "@fontsource/baloo-2/vietnamese-600.css";
import "@fontsource/baloo-2/vietnamese-700.css";

/** Families that ship with the editor (have a Vietnamese face). */
export const BUNDLED_FAMILIES = ["Be Vietnam Pro", "Baloo 2"] as const;
