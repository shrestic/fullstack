import json
import logging

from app.core.logging import JsonFormatter, RequestIdFilter, request_id_var


def make_record(**extra: object) -> logging.LogRecord:
    record = logging.LogRecord("app.test", logging.INFO, __file__, 1, "hello %s", ("world",), None)
    record.__dict__.update(extra)
    return record


def test_filter_attaches_current_request_id():
    token = request_id_var.set("abc123")
    try:
        record = make_record()
        RequestIdFilter().filter(record)
    finally:
        request_id_var.reset(token)

    assert record.__dict__["request_id"] == "abc123"


def test_json_formatter_emits_message_request_id_and_event_fields():
    record = make_record(request_id="abc123", status=201, route="/api/v1/todos/", unrelated="x")

    entry = json.loads(JsonFormatter().format(record))

    assert entry["message"] == "hello world"
    assert entry["request_id"] == "abc123"
    assert (entry["status"], entry["route"]) == (201, "/api/v1/todos/")
    assert "unrelated" not in entry


def test_json_formatter_includes_stack_trace():
    try:
        raise ValueError("bad")
    except ValueError:
        record = logging.LogRecord(
            "app", logging.ERROR, __file__, 1, "failed", (), __import__("sys").exc_info()
        )

    entry = json.loads(JsonFormatter().format(record))

    assert "ValueError: bad" in entry["exception"]
