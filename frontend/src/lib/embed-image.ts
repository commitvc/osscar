/**
 * Caching for the badge and share-card images that third-party pages embed.
 * An embed that names no quarter follows the current one, so an image is kept
 * for minutes only: embeds must move to a new quarter soon after its release.
 * A refusal is never kept, because a hidden rank may be revealed at any moment.
 */
export const EMBED_IMAGE_CACHE_HEADERS = {
  "Cache-Control": "public, max-age=300, s-maxage=300",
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
