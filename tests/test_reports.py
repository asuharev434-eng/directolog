from __future__ import annotations

from directolog.integrations.yandex.reports import parse_tsv_report


def test_parse_tsv_report_with_headers_and_summary() -> None:
    text = (
        "\ufeffReportName\tDaily\n"
        "Date\tCampaignId\tClicks\tCost\n"
        "2026-06-15\t123\t10\t42.50\n"
        "Total:\t\t10\t42.50\n"
    )

    rows = parse_tsv_report(text)

    assert rows == [{"Date": "2026-06-15", "CampaignId": "123", "Clicks": "10", "Cost": "42.50"}]


def test_parse_tsv_report_empty() -> None:
    assert parse_tsv_report("ReportName\tEmpty\n") == []


def test_parse_tsv_report_skips_malformed_rows() -> None:
    text = "Date\tClicks\n2026-06-15\t10\nbad-row\n"

    rows = parse_tsv_report(text)

    assert rows == [{"Date": "2026-06-15", "Clicks": "10"}]
