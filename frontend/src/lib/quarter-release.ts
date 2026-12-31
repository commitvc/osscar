import type { Quarter } from "@/types";

/**
 * Preview deployments and local development review a quarter before release.
 * Everything else, a self-hosted build included, serves released quarters only.
 */
export function reviewsUnreleasedQuarters(env: {
  VERCEL_ENV?: string;
  NODE_ENV?: string;
}): boolean {
  return env.VERCEL_ENV === "preview" || env.NODE_ENV === "development";
}

/**
 * Quarters a visitor may open. A quarter is loaded into the database before it
 * is made current so its preview deployment can be reviewed; until then the
 * production site must not list it, rank it, or serve its cards and badges.
 */
export function selectReleasedQuarters(
  quarters: readonly Quarter[],
  { includeUnreleased }: { includeUnreleased: boolean },
): Quarter[] {
  if (includeUnreleased) return [...quarters];

  const current = quarters.find((quarter) => quarter.is_current);
  if (!current) {
    throw new Error("No current OSSCAR quarter is configured.");
  }
  return quarters.filter(
    (quarter) => quarter.quarter_start <= current.quarter_start,
  );
}
