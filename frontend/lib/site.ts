/** The site's one public address, used for canonical links, previews and the sitemap. Set
 * NEXT_PUBLIC_SITE_URL at build time when hosting a copy elsewhere. */
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? "https://backtestautopsy.com").replace(/\/+$/, "");

/** Only these pages say something to a visitor without audits; the rest is a private workspace. */
export const PUBLIC_PAGES = ["/", "/docs"] as const;
