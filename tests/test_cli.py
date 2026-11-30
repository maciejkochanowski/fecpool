import json

import pytest

from fecpool import farm_sheet, target_group
from fecpool.cli import main, run

METHOD = ["--variant", "whole_chamber", "--species", "ascaris_suum"]


def test_plan_matches_the_readme_example():
    result, text = run(["plan", "--prevalence", "0.1", "--threshold", "200", "--pool-size", "1", "5", "10"] + METHOD)
    assert [r["pools"] for r in result["rows"]] == [29, 7, 5]
    assert [r["animals"] for r in result["rows"]] == [29, 35, 50]
    assert "Animals per pool" in text


def test_check_and_negative():
    result, text = run(["check", "--pools", "6", "--pool-size", "5", "--prevalence", "0.1", "--threshold", "200"] + METHOD)
    assert result["detection"] == pytest.approx(0.927, abs=5e-4)
    result, text = run(["negative", "--pools", "6", "--pool-size", "5", "--threshold", "200"] + METHOD)
    assert result["upper_limit"] == pytest.approx(0.114, abs=5e-4)
    result, text = run(["negative", "--pools", "2", "--pool-size", "5", "--threshold", "5", "--variant", "two_grids"])
    assert result["upper_limit"] is None and "nothing is excluded" in text


def test_farm_sheet_groups_parasites_by_age_group():
    sheet = farm_sheet(0.1, 200, 5, variant="whole_chamber")
    assert {g["age_group"]: g["parasites"] for g in sheet["age_groups"]} == {
        "suckling piglets": ["coccidia", "Strongyloides spp."],
        "fatteners": ["Ascaris suum"],
        "sows": ["Oesophagostomum spp.", "Trichuris suis"]}
    assert [r["validated_profile"] for r in sheet["parasites"]] == [False, False, True, False, False]
    assert target_group("Trichuris suis") == "sows"
    with pytest.raises(ValueError):
        farm_sheet(0.1, 200, 5)


def test_main_prints_json_and_reports_errors(capsys):
    assert main(["plan", "--prevalence", "0.1", "--threshold", "200", "--json"] + METHOD) == 0
    assert json.loads(capsys.readouterr().out)["rows"][0]["pool_size"] == 1
    assert main(["plan", "--prevalence", "0.1", "--threshold", "200"]) == 2
    assert "give the variant" in capsys.readouterr().err
    assert main(["check", "--pools", "9", "--pool-size", "5", "--prevalence", "0.1", "--threshold", "200",
                 "--group-size", "30"] + METHOD) == 2
    assert main(["targets"]) == 0
