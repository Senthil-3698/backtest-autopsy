import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/site";

// Workspace and shared-report pages stay crawlable on purpose: they answer with a noindex header
// (next.config.ts), which a crawler can only obey if it is allowed to fetch the page.
export default function robots(): MetadataRoute.Robots {
  return { rules: { userAgent: "*", allow: "/", disallow: "/api/" }, sitemap: `${SITE_URL}/sitemap.xml` };
}
