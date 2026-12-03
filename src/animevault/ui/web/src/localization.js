import { useCallback, useEffect, useState } from "react";

export const isRtlLocale = (locale) => locale === "ar" || locale === "ur";

export function useLocalization(bridge, locale = "en") {
  const [catalog, setCatalog] = useState({});

  useEffect(() => {
    let active = true;
    if (!bridge || typeof bridge.getLocalization !== "function") {
      setCatalog({});
      return () => { active = false; };
    }

    bridge.getLocalization(locale, (raw) => {
      if (!active) return;
      try {
        const messages = JSON.parse(raw || "{}");
        setCatalog(messages && typeof messages === "object" && !Array.isArray(messages) ? messages : {});
      } catch (error) {
        console.error("Could not load UI translations:", error);
        setCatalog({});
      }
    });

    return () => { active = false; };
  }, [bridge, locale]);

  return useCallback(
    (text, values = {}) => String(
      Object.prototype.hasOwnProperty.call(catalog, text) ? catalog[text] : text,
    ).replace(/\{([A-Za-z_]\w*)\}/g, (match, key) =>
      Object.prototype.hasOwnProperty.call(values, key) ? String(values[key]) : match),
    [catalog],
  );
}
