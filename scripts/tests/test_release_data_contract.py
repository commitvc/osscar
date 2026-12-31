from argparse import Namespace
from copy import deepcopy
from datetime import date, timedelta
from typing import Any

import pandas as pd
import pytest

from scripts.ingest_quarter import (
    make_quarter_current,
    parse_json_array,
    validate_args,
    validate_rows,
)
from scripts.validate_release_data import (
    Audit,
    SourceData,
    compare_release_sources,
    validate_records,
)


def weekly_points(values: list[int]) -> list[dict[str, int | str]]:
    first_bucket = date(2026, 4, 5)
    return [
        {
            "date": (first_bucket + timedelta(days=7 * index)).isoformat(),
            "value": value,
        }
        for index, value in enumerate(values)
    ]


def valid_record() -> dict[str, Any]:
    stars = list(range(100, 113))
    contributors = list(range(20, 33))
    package_downloads = [40, 35, 50, 45, 60, 55, 70, 65, 80, 75, 90, 85, 100]
    return {
        "quarter_start": "2026-04-01",
        "quarter_end": "2026-06-30",
        "owner_id": "owner-1",
        "owner_login": "example",
        "owner_name": "Example",
        "owner_url": "https://github.com/example",
        "owner_logo": None,
        "homepage_url": None,
        "owner_description": None,
        "division": "emerging",
        "division_rank": 1,
        "github_stars_start": stars[0],
        "github_stars_end": stars[-1],
        "github_stars_growth_rate": 0.12,
        "github_stars_growth_percentile": 50.0,
        "github_stars_final_weight": 0.5,
        "github_contributors_start": contributors[0],
        "github_contributors_end": contributors[-1],
        "github_contributors_growth_rate": 0.6,
        "github_contributors_growth_percentile": 50.0,
        "github_contributors_final_weight": 0.5,
        "package_downloads_start": package_downloads[0],
        "package_downloads_end": package_downloads[-1],
        "package_downloads_growth_rate": 1.5,
        "package_downloads_growth_percentile": 50.0,
        "package_downloads_final_weight": 0.5,
        "github_stars_weekly": weekly_points(stars),
        "github_contributors_weekly": weekly_points(contributors),
        "npm_weekly": weekly_points(package_downloads),
        "pypi_weekly": [],
        "cargo_weekly": [],
        "repositories": [
            {
                "url": "https://github.com/example/project",
                "name": "project",
                "stars": 100,
                "forks": 10,
            }
        ],
    }


def audit_record(record: dict[str, Any]) -> Audit:
    audit = Audit(max_examples=20)
    validate_records(SourceData(label="fixture", rows=[record]), audit)
    return audit


def test_valid_release_record_accepts_fluctuating_package_downloads() -> None:
    audit = audit_record(valid_record())

    assert audit.failures == 0


def test_contributor_series_cannot_decrease() -> None:
    record = deepcopy(valid_record())
    record["github_contributors_weekly"][6]["value"] = record["github_contributors_weekly"][5]["value"] - 1

    audit = audit_record(record)

    assert any("github_contributors_weekly decreases" in example for example in audit.examples)


def test_star_series_accepts_net_declines() -> None:
    record = deepcopy(valid_record())
    record["github_stars_weekly"][6]["value"] = record["github_stars_weekly"][5]["value"] - 1

    audit = audit_record(record)

    assert audit.failures == 0


def test_star_scalars_accept_a_net_quarterly_decline() -> None:
    record = deepcopy(valid_record())
    for point in record["github_stars_weekly"]:
        point["value"] = 100
    record["github_stars_weekly"][-1]["value"] = 99
    record["github_stars_start"], record["github_stars_end"] = 100, 99

    audit = audit_record(record)

    assert not any("github_stars_end" in example for example in audit.examples)


def test_package_series_rejects_weekly_gaps() -> None:
    record = deepcopy(valid_record())
    del record["npm_weekly"][6]

    audit = audit_record(record)

    assert any("npm_weekly gap" in example for example in audit.examples)


def test_metric_start_must_match_first_weekly_bucket() -> None:
    record = deepcopy(valid_record())
    record["github_contributors_start"] = 1

    audit = audit_record(record)

    assert any(
        "github_contributors_weekly first value 20 does not match metric start value 1"
        in example
        for example in audit.examples
    )


def test_package_boundaries_must_match_weekly_buckets() -> None:
    record = deepcopy(valid_record())
    record["package_downloads_start"] = 1

    audit = audit_record(record)

    assert any(
        "package series first values sum to 40" in example
        for example in audit.examples
    )


def test_weekly_points_must_use_sunday_bucket_dates() -> None:
    record = deepcopy(valid_record())
    record["github_stars_weekly"][0]["date"] = "2026-04-06"

    audit = audit_record(record)

    assert any("is not a Sunday bucket" in example for example in audit.examples)


def test_ingestion_parses_only_arrays_or_scalar_nulls() -> None:
    assert parse_json_array(pd.NA, column="npm_weekly", row_label="row 0") == []
    assert parse_json_array([{"value": 1}], column="npm_weekly", row_label="row 0") == [
        {"value": 1}
    ]

    with pytest.raises(ValueError, match="expected npm_weekly to be a JSON array string"):
        parse_json_array({"value": 1}, column="npm_weekly", row_label="row 0")


def test_ingestion_rejects_noncanonical_quarter_metadata() -> None:
    args = Namespace(
        quarter_id="Q2_2026",
        quarter_label="Q2 2026",
        quarter_start="2026-04-01",
        quarter_end="2026-07-01",
        dry_run=True,
        make_current=False,
    )

    with pytest.raises(SystemExit, match="must span 2026-04-01 through 2026-06-30"):
        validate_args(args)


def test_ingestion_rejects_duplicate_organizations_instead_of_dropping_them() -> None:
    def row(owner_id: str, owner_login: str, division: str) -> dict[str, Any]:
        return {
            "owner_id": owner_id,
            "owner_login": owner_login,
            "division": division,
            "division_rank": 1,
            **{column: [] for column in (
                "github_stars_weekly",
                "github_contributors_weekly",
                "npm_weekly",
                "pypi_weekly",
                "cargo_weekly",
                "repositories",
            )},
        }

    rows = [
        row("owner-1", "Example", "emerging"),
        row("owner-1", "Other", "scaling"),
    ]

    with pytest.raises(SystemExit, match="duplicate owner_id values are not publishable"):
        validate_rows(rows)


def test_published_source_must_match_release_artifact() -> None:
    artifact = valid_record()
    published = deepcopy(artifact)
    published["github_stars_end"] = 999
    audit = Audit(max_examples=20)

    compare_release_sources(
        SourceData(label="artifact", rows=[artifact]),
        SourceData(label="database", rows=[published]),
        audit,
    )

    assert any(
        "github_stars_end differs from artifact" in example
        for example in audit.examples
    )


class QuartersTable:
    """The quarters table behind Supabase: one upsert is one statement, applied
    row by row under the unique index that allows a single current quarter."""

    def __init__(self, current: str) -> None:
        self.rows = {
            quarter_id: {"id": quarter_id, "label": quarter_id, "is_current": quarter_id == current}
            for quarter_id in ("Q4_2026", "Q2_2026", "Q3_2026")
        }
        self.current_after_each_statement: list[list[str]] = []

    def table(self, name: str) -> "QuartersTable":
        assert name == "quarters"
        return self

    def select(self, _columns: str) -> "QuartersTable":
        self.data = [dict(row) for row in self.rows.values()]
        return self

    def upsert(self, rows: list[dict[str, Any]], on_conflict: str) -> "QuartersTable":
        for row in rows:
            self.rows[row[on_conflict]] = row
            assert len(self.current()) <= 1, "duplicate key: quarters_is_current_uniq"
        self.current_after_each_statement.append(self.current())
        return self

    def execute(self) -> "QuartersTable":
        return self

    def current(self) -> list[str]:
        return [row["id"] for row in self.rows.values() if row["is_current"]]


@pytest.mark.parametrize("target", ["Q4_2026", "Q3_2026", "Q2_2026"])
def test_a_quarter_becomes_current_with_no_moment_without_one(target: str) -> None:
    quarters = QuartersTable(current="Q3_2026")

    make_quarter_current(quarters, target)

    assert quarters.current_after_each_statement == [[target]]
