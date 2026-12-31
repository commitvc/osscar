import assert from "node:assert/strict";
import { test } from "node:test";

import type { Quarter } from "@/types";
import { reviewsUnreleasedQuarters, selectReleasedQuarters } from "./quarter-release";

const quarter = (id: string, start: string, isCurrent = false): Quarter => ({
  id,
  label: id.replace("_", " "),
  quarter_start: start,
  quarter_end: start,
  is_current: isCurrent,
  published_at: start,
});

const loaded = [
  quarter("Q4_2026", "2026-10-01"),
  quarter("Q3_2026", "2026-07-01", true),
  quarter("Q2_2026", "2026-04-01"),
];

const ids = (quarters: Quarter[]) => quarters.map(({ id }) => id);

test("hides a loaded quarter until it is made current", () => {
  assert.deepEqual(
    ids(selectReleasedQuarters(loaded, { includeUnreleased: false })),
    ["Q3_2026", "Q2_2026"],
  );
});

test("shows a loaded quarter on deployments that review it", () => {
  assert.deepEqual(
    ids(selectReleasedQuarters(loaded, { includeUnreleased: true })),
    ["Q4_2026", "Q3_2026", "Q2_2026"],
  );
});

test("refuses to guess what is released when no quarter is current", () => {
  assert.throws(
    () => selectReleasedQuarters([quarter("Q4_2026", "2026-10-01")], { includeUnreleased: false }),
    /No current OSSCAR quarter/,
  );
});

test("only previews and local development review unreleased quarters", () => {
  assert.equal(reviewsUnreleasedQuarters({ VERCEL_ENV: "preview", NODE_ENV: "production" }), true);
  assert.equal(reviewsUnreleasedQuarters({ NODE_ENV: "development" }), true);
  assert.equal(reviewsUnreleasedQuarters({ VERCEL_ENV: "production", NODE_ENV: "production" }), false);
  assert.equal(reviewsUnreleasedQuarters({ NODE_ENV: "production" }), false);
});
