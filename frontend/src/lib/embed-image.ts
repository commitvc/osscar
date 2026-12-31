/**
 * Caching for the badge and share-card images that third-party pages embed.
 * An image is stable for a day. A refusal is not: a rank that is hidden now may
 * be revealed in a minute, so a CDN must never keep answering "not found".
 */
export const EMBED_IMAGE_CACHE_HEADERS = {
  "Cache-Control": "public, max-age=86400, s-maxage=86400",
};

export function embedImageError(status: number, body: string): Response {
  return new Response(body, {
    status,
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}
