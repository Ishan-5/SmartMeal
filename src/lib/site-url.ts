/**
 * Canonical origin for metadata, robots and the sitemap.
 *
 * Vercel's system variables win over a hand-set `APP_URL` because that value
 * can drift from the domain the app is actually served on — and a canonical
 * link that points at another deployment sends search engines and social
 * cards to the wrong site.
 */
export function siteUrl(): string {
  const candidates = [
    process.env.NEXT_PUBLIC_SITE_URL,
    process.env.VERCEL_PROJECT_PRODUCTION_URL
      ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`
      : "",
    process.env.APP_URL,
    process.env.VERCEL_URL ? `https://${process.env.VERCEL_URL}` : "",
  ];

  for (const candidate of candidates) {
    const value = candidate?.trim();
    if (!value) continue;
    try {
      return new URL(value).origin;
    } catch {
      continue;
    }
  }

  return "http://localhost:3000";
}
