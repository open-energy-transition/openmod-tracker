# SPDX-FileCopyrightText: openmod-tracker contributors
#
# SPDX-License-Identifier: MIT

"""Update the PyPI monthly download stats file by querying BigQuery."""

from pathlib import Path

import click
import pandas as pd
from google.cloud import bigquery


def query_file_downloads(
    package_name_list: list[str],
    months_back: int,
    bigquery_project_name: str = "openmod-tracker",
) -> pd.DataFrame:
    """Perform the BigQuery query to get the number of downloads for each package over a specified period, grouped by month and project.

    Args:
        package_name_list (list[str]): List of package names to query.
        months_back (int): Number of months to look back.
        bigquery_project_name (str): The BigQuery project name, by default "openmod-tracker".

    Returns:
        pd.DataFrame: DataFrame containing the number of downloads for each package, grouped by month and project.
    """
    # Validate and sanitize months_back
    try:
        months_back = int(months_back)
    except (ValueError, TypeError):
        raise ValueError("months_back must be an integer")

    if months_back <= 0:
        raise ValueError("months_back must be a positive integer")

    client = bigquery.Client(project=bigquery_project_name)

    query = f"""
    SELECT
      COUNT(*) AS num_downloads,
      DATE_TRUNC(DATE(timestamp), MONTH) AS `month`,
      file.project AS `project`
    FROM `bigquery-public-data.pypi.file_downloads`
    WHERE
      details.ci is NULL
      AND DATE(timestamp)
        BETWEEN DATE_TRUNC(DATE_SUB(CURRENT_DATE(), INTERVAL {months_back + 1} MONTH), MONTH)
        AND LAST_DAY(DATE_SUB(CURRENT_DATE(), INTERVAL 1 MONTH))
      AND file.project IN UNNEST(@projects)
    GROUP BY `month`, `project`
    ORDER BY `month` DESC
    """
    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ArrayQueryParameter("projects", "STRING", package_name_list)
        ]
    )
    query_job = client.query(query, job_config=job_config)
    df = query_job.to_dataframe()
    return df


def merge_pypi_downloads(new_df: pd.DataFrame, cached_df: pd.DataFrame) -> pd.DataFrame:
    """Combine queried and cached PyPI downloads, preferring queried values for overlapping package-months.

    Args:
        new_df (pd.DataFrame): Newly queried downloads with `num_downloads`, `month` and `project` columns.
        cached_df (pd.DataFrame): Previously stored downloads with the same columns.

    Returns:
        pd.DataFrame: Combined downloads, sorted by month (descending) and project.
    """
    combined = pd.concat([new_df, cached_df], ignore_index=True)
    combined["month"] = pd.to_datetime(combined["month"]).dt.strftime("%Y-%m-%d")
    return (
        combined.drop_duplicates(subset=["month", "project"], keep="first")
        .sort_values(["month", "project"], ascending=[False, True])
        .reset_index(drop=True)
    )


@click.command()
@click.option(
    "--package-downloads",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="CSV file with a `pypi_package_name` column listing the PyPI packages to query.",
    default="user_analysis/output/package_downloads.csv",
)
@click.option(
    "--pypi-path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="CSV file with PyPI downloads per month and package, updated in place.",
    default="inventory/output/pypi_downloads.csv",
)
@click.option(
    "--months-back", type=int, help="Number of months back to query.", default=24
)
def cli(package_downloads: Path, pypi_path: Path, months_back: int) -> None:
    """Query BigQuery for PyPI downloads of all known packages and update the stored CSV."""
    packages = (
        pd.read_csv(package_downloads, usecols=["pypi_package_name"])
        .pypi_package_name.dropna()
        .unique()
        .tolist()
    )
    new_df = query_file_downloads(packages, months_back=months_back)
    merged = merge_pypi_downloads(new_df, pd.read_csv(pypi_path))
    merged[["num_downloads", "month", "project"]].to_csv(pypi_path, index=False)


if __name__ == "__main__":
    cli()
