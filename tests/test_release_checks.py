import pytest

from scripts.check_local import count_passed


def test_local_receipt_counts_only_green_results(tmp_path):
    report = tmp_path / "results.xml"
    report.write_text(
        '<testsuites><testsuite tests="9" failures="0" errors="0" skipped="0"/></testsuites>'
    )
    assert count_passed(report) == 9


@pytest.mark.parametrize("problem", ["empty", "skipped", "errors", "failures"])
def test_local_receipt_rejects_partial_runs(tmp_path, problem):
    report = tmp_path / "results.xml"
    report.write_text(
        f'<testsuites><testsuite tests="{int(problem != "empty")}" '
        f'failures="{int(problem == "failures")}" errors="{int(problem == "errors")}" '
        f'skipped="{int(problem == "skipped")}"/></testsuites>'
    )
    with pytest.raises(SystemExit, match="Incomplete test run"):
        count_passed(report)
