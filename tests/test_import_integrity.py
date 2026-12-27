"""导入约束时，错误数据不能在进入调度器之前被静默修改。"""

from __future__ import annotations

import openpyxl
import pytest

from smartsched.dataio import instance_from_csv_text, instance_from_dict, load_excel
from smartsched.exceptions import DataFormatError

CSV_HEADER = "job_id,operation_id,operation_sequence,machine_id,duration,priority,release_time,setup_family\n"


@pytest.fixture
def payload():
    return {
        "name": "tiny",
        "machines": [{"id": "M"}],
        "jobs": [{"id": "J", "operations": [{"id": "O", "processing_times": {"M": 3}}]}],
    }


@pytest.mark.parametrize("value", [True, 3.9, float("inf"), float("nan")])
def test_json_rejects_invalid_durations(payload, value):
    payload["jobs"][0]["operations"][0]["processing_times"]["M"] = value
    with pytest.raises(DataFormatError, match="processing_times"):
        instance_from_dict(payload)


def test_json_setup_times_cannot_be_dropped_or_replaced(payload):
    payload["setup_times"] = {("INITIAL", "default"): 12}
    assert instance_from_dict(payload).setup_time("INITIAL", "default") == 12
    payload["setup_times"] = {"INITIAL,default": 12}
    with pytest.raises(DataFormatError, match="setup_times"):
        instance_from_dict(payload)
    change = {"from": "INITIAL", "to": "default", "duration": 12}
    payload["setup_times"] = [change, {**change, "duration": 0}]
    with pytest.raises(DataFormatError, match="重复"):
        instance_from_dict(payload)


def test_csv_preserves_integer_values_and_machine_order():
    data = CSV_HEADER + "J,O,0,M2,3.0,,0,A\nJ,O,0,M1,9007199254740993,1,0,A\n"
    job = instance_from_csv_text(data).jobs[0]
    assert job.priority == 1
    assert list(job.operations[0].processing_times.items()) == [("M2", 3), ("M1", 9007199254740993)]


@pytest.mark.parametrize(
    "row",
    [
        "J,O,0,M1,3.9,1,0,A",
        "J,O,0,M1,3.0000000000000001,1,0,A",
        "J,O,0,M1,3,0,0,A",
        "J,O,0,M1,3,1,0.5,A",
    ],
)
def test_csv_rejects_invalid_numbers(row):
    with pytest.raises(DataFormatError):
        instance_from_csv_text(CSV_HEADER + row)


@pytest.mark.parametrize(
    "other",
    [
        "J,O,0,M1,9,1,0,A",
        "J,O,0,M2,3,2,0,A",
        "J,O,0,M2,3,1,8,A",
        "J,O,0,M2,3,1,0,B",
        "J,P,0,M2,3,1,0,A",
    ],
)
def test_csv_rejects_conflicting_rows(other):
    with pytest.raises(DataFormatError, match="第 3 行"):
        instance_from_csv_text(CSV_HEADER + "J,O,0,M1,3,1,0,A\n" + other)


@pytest.fixture
def workbook(monkeypatch):
    # 在内存中构造手工编辑过的工作簿，文件级读写另有往返测试。
    book = openpyxl.Workbook()
    for name, header, row in [
        ("jobs", ["job_id", "priority"], ["J", 1]),
        ("machines", ["machine_id"], ["M"]),
        (
            "operations",
            ["job_id", "operation_id", "operation_name", "sequence", "machine_id", "duration"],
            ["J", "O", "", 0, "M", 3],
        ),
        ("unavailable", ["machine_id", "start", "end"], ["M", 2, 5]),
        ("setup_times", ["from_family", "to_family", "duration"], ["INITIAL", "default", 1]),
    ]:
        sheet = book.create_sheet(name)
        sheet.append(header)
        sheet.append(row)
    monkeypatch.setattr(openpyxl, "load_workbook", lambda path, data_only: book)
    return book


@pytest.mark.parametrize(
    ("sheet", "row"),
    [
        ("operations", ["X", "P", "", 0, "M", 3]),
        ("operations", ["J", "O", "", 0, "M", 5]),
        ("operations", ["J", "P", "", 0, "M", 3]),
        ("unavailable", ["X", 0, 1]),
        ("setup_times", ["INITIAL", "default", 0]),
    ],
)
def test_excel_rejects_unknown_or_duplicate_rows(workbook, sheet, row):
    assert load_excel("tiny.xlsx").num_operations == 1
    workbook[sheet].append(row)
    with pytest.raises(DataFormatError):
        load_excel("tiny.xlsx")


@pytest.mark.parametrize(
    ("sheet", "cell", "value"),
    [
        ("jobs", "B2", 0),
        ("operations", "F2", 3.9),
        ("unavailable", "B2", 2.9),
    ],
)
def test_excel_rejects_invalid_numbers(workbook, sheet, cell, value):
    workbook[sheet][cell] = value
    with pytest.raises(DataFormatError):
        load_excel("tiny.xlsx")
