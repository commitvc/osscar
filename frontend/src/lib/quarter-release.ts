import type { Quarter } from "@/types";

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
