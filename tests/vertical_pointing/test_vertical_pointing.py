"""Tests for vertical pointing (radar, mwr) script."""

import logging
import runpy
import shutil
from types import SimpleNamespace

import pandas as pd
from click.testing import CliRunner

from ccres_labelling_tools.vertical_pointing.check_vertical_pointing import process_day
from ccres_labelling_tools.vertical_pointing.cli import (
    main as vertical_pointing_main,
)


def test_vertical_pointing(
    conf_pointing_dir,
    vertical_pointing_files,
    vertical_pointing_params,
    data_output_dir,
):
    """Test that the script computes the vertical pointing of each instrument."""
    output_dir = data_output_dir / "vertical_pointing"
    # remove the outputs of a previous run so that they cannot hide a failure
    shutil.rmtree(output_dir, ignore_errors=True)

    runner = CliRunner()
    result = runner.invoke(
        vertical_pointing_main,
        [
            "--site",
            "Juelich",
            "--site",
            "Palaiseau",
            "--site",
            "Payerne",
            "--date",
            "20261001",
            "20261031",
            "--conf-nfs",
            str(conf_pointing_dir.parent / "conf_nf_ccres.py"),
            "--conf-params",
            str(vertical_pointing_params),
            "--output_dir",
            str(output_dir),
        ],
    )

    # Check that the command succeeded
    assert result.exit_code == 0, (
        f"Command failed with return code {result.exit_code}.\n"
        f"{result.output}\n{result.exception}"
    )

    # Check that each instrument has values on the days with a file
    for file in vertical_pointing_files:
        site, date = file["site"], file["date"]
        short_pid = file["pid"].split(".")[-1][:8]
        instrument_type = "mwr" if file["product"] == "mwr-l1c" else "radar"
        csv_files = list(
            (output_dir / site).glob(
                f"*_{short_pid}_{instrument_type}_vertical_pointing.csv"
            )
        )
        assert len(csv_files) == 1, f"No output for {site} {short_pid}"

        df = pd.read_csv(csv_files[0], index_col=0, parse_dates=True)
        day = df.loc[date, "percentage_vertical_pointing"]
        assert day.notna().any(), f"No value for {site} {short_pid} on {date}"


def test_missing_file_is_logged(vertical_pointing_params, caplog):
    """Test that a day without file gives NaN and a warning."""
    params = SimpleNamespace(**runpy.run_path(str(vertical_pointing_params)))

    with caplog.at_level(logging.WARNING):
        df = process_day(
            "juelich",
            pd.Timestamp("2026-10-01"),
            "mwr",
            "https://hdl.handle.net/21.12132/3.1668271e8d364263",
            "hatpro",
            params,
        )

    assert df["percentage_vertical_pointing"].isna().all()
    assert "No mwr file found for juelich on 2026-10-01 (pid 1668271e)" in caplog.text
    assert "20261001_juelich_hatpro-l1c_1668271e.nc" in caplog.text
