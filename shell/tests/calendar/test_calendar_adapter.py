import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT_DIR = Path(__file__).resolve().parents[2] / "scripts" / "calendar"
sys.path.insert(0, str(SCRIPT_DIR))
import calendar_adapter
from calendar_series import change_series
from calendar_store import CalendarStore


class FakeRequest:
    def __init__(self, result):
        self.result = result
        self.headers = {}

    def execute(self):
        return self.result


class FakeHttpError(RuntimeError):
    def __init__(self, status):
        super().__init__(f"HTTP {status}")
        self.resp = type("Response", (), {"status": status})()


class SequenceRequest(FakeRequest):
    def __init__(self, results):
        super().__init__(None)
        self.results = list(results)
        self.calls = 0

    def execute(self):
        self.calls += 1
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class FakeEvents:
    def __init__(self):
        self.last = None

    def patch(self, **kwargs):
        self.last = FakeRequest({
            "id": kwargs["eventId"], "etag": "new", "summary": kwargs["body"].get("summary", "Event"),
            "start": {"dateTime": "2026-08-12T09:00:00Z"},
            "end": {"dateTime": "2026-08-12T10:00:00Z"},
        })
        return self.last

    def insert(self, **kwargs):
        self.last = FakeRequest({
            **kwargs["body"], "etag": "created",
            "start": kwargs["body"]["start"], "end": kwargs["body"]["end"],
        })
        return self.last

    def get(self, **kwargs):
        self.last = FakeRequest({
            "id": kwargs["eventId"], "etag": "current", "summary": "Created",
            "start": {"dateTime": "2026-08-12T09:00:00Z"},
            "end": {"dateTime": "2026-08-12T10:00:00Z"},
        })
        return self.last


class FakeService:
    def __init__(self):
        self.events_api = FakeEvents()

    def events(self):
        return self.events_api


class FakeRefreshEvents:
    def __init__(self, results):
        self.results = results

    def list(self, **kwargs):
        result = self.results[kwargs["calendarId"]]
        if isinstance(result, Exception):
            return SequenceRequest([result])
        return FakeRequest({"items": result})


class FakeRefreshService:
    def __init__(self, calendars, results):
        self.calendars = calendars
        self.events_api = FakeRefreshEvents(results)

    def calendarList(self):
        return self

    def list(self, **kwargs):
        return FakeRequest({"items": self.calendars})

    def events(self):
        return self.events_api

    def colors(self):
        return self

    def get(self):
        return FakeRequest({"event": {}})


class CalendarAdapterTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = CalendarStore(Path(self.temp.name) / "calendar.sqlite3")

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def seed(self, role="owner", allowed=True):
        calendar = {"id": "main", "summary": "Main", "accessRole": role, "write_allowed": allowed}
        event = {"id": "event", "etag": "old", "summary": "Event", "start": {"dateTime": "2026-08-12T09:00:00Z"}, "end": {"dateTime": "2026-08-12T10:00:00Z"}}
        self.store.replace_calendar_slice(calendar, [event], "2026-08-01T00:00:00Z", "2026-09-01T00:00:00Z")

    def test_adapter_rejects_read_only_before_building_client(self):
        self.seed(role="reader")
        with patch.object(calendar_adapter, "build_gcal_client") as build:
            with self.assertRaises(PermissionError):
                calendar_adapter.mutate(self.store, "update", {"calendar_id": "main", "event_id": "event", "changes": {"summary": "No"}})
        build.assert_not_called()

    def test_update_sends_if_match(self):
        self.seed()
        service = FakeService()
        with patch.object(calendar_adapter, "build_gcal_client", return_value=object()), patch.object(calendar_adapter, "service_from_client", return_value=service):
            result = calendar_adapter.mutate(self.store, "update", {"calendar_id": "main", "event_id": "event", "etag": "old", "changes": {"summary": "Changed"}})
        self.assertEqual(service.events_api.last.headers["If-Match"], "old")
        self.assertEqual(result["event"]["title"], "Changed")

    def test_create_uses_controller_generated_id(self):
        self.seed()
        service = FakeService()
        payload = {
            "calendar_id": "main",
            "create_id": "abc123def456",
            "event": {
                "summary": "Created",
                "start": {"dateTime": "2026-08-12T09:00:00Z"},
                "end": {"dateTime": "2026-08-12T10:00:00Z"},
            },
        }
        with patch.object(calendar_adapter, "build_gcal_client", return_value=object()), patch.object(calendar_adapter, "service_from_client", return_value=service):
            result = calendar_adapter.mutate(self.store, "create", payload)
        self.assertEqual(result["provider_event"]["id"], "abc123def456")
        self.assertEqual(result["event"]["id"], "abc123def456")

    def test_api_execute_retries_only_transient_http_statuses(self):
        request = SequenceRequest([FakeHttpError(503), FakeHttpError(503), {"ok": True}])
        with patch.object(calendar_adapter.time, "sleep") as sleep:
            self.assertEqual(calendar_adapter.api_execute(request), {"ok": True})
        self.assertEqual(request.calls, 3)
        self.assertEqual(sleep.call_count, 2)

        request = SequenceRequest([FakeHttpError(403), {"ok": True}])
        with self.assertRaises(calendar_adapter.ProviderFailure):
            calendar_adapter.api_execute(request)
        self.assertEqual(request.calls, 1)

    def test_api_execute_keeps_uncertainty_after_a_transient_retry(self):
        request = SequenceRequest([FakeHttpError(503), FakeHttpError(404)])
        with patch.object(calendar_adapter.time, "sleep"), self.assertRaises(calendar_adapter.ProviderFailure) as raised:
            calendar_adapter.api_execute(request)
        self.assertEqual(raised.exception.status, 404)
        self.assertTrue(raised.exception.uncertain)

    def test_reconcile_finds_completed_create(self):
        self.seed()
        service = FakeService()
        payload = {
            "operation": "create",
            "request": {
                "calendar_id": "main",
                "create_id": "created-id",
                "event": {
                    "summary": "Created",
                    "start": {"dateTime": "2026-08-12T09:00:00Z"},
                    "end": {"dateTime": "2026-08-12T10:00:00Z"},
                },
            },
        }
        with patch.object(calendar_adapter, "build_gcal_client", return_value=object()), patch.object(calendar_adapter, "service_from_client", return_value=service):
            result = calendar_adapter.reconcile(self.store, payload)
        self.assertEqual(result["state"], "applied")
        self.assertEqual(result["event"]["id"], "created-id")

    def test_error_classification_keeps_status_and_uncertainty(self):
        conflict = calendar_adapter.ProviderFailure(FakeHttpError(412))
        self.assertEqual(calendar_adapter.classify_error(conflict)["code"], "etag_conflict")
        unavailable = calendar_adapter.classify_error(calendar_adapter.ProviderFailure(FakeHttpError(503)))
        self.assertEqual(unavailable["code"], "provider_unavailable")
        self.assertTrue(unavailable["details"]["uncertain"])

    def test_refresh_reports_only_slices_that_completed(self):
        calendars = [
            {"id": "main", "summary": "Main", "accessRole": "owner", "selected": True},
            {"id": "failed", "summary": "Failed", "accessRole": "reader", "selected": True},
        ]
        service = FakeRefreshService(calendars, {"main": [], "failed": FakeHttpError(503)})
        with patch.object(calendar_adapter, "build_gcal_client", return_value=object()), \
                patch.object(calendar_adapter, "service_from_client", return_value=service), \
                patch.object(calendar_adapter, "allow_list", side_effect=lambda value: value), \
                patch.object(calendar_adapter.time, "sleep"):
            result = calendar_adapter.refresh(self.store, "2026-08-01T00:00:00Z", "2026-09-01T00:00:00Z")
        self.assertEqual(result["refreshed_calendar_ids"], ["main"])
        self.assertEqual([item["calendar_id"] for item in result["partial_failures"]], ["failed"])


class SeriesTests(unittest.TestCase):
    def setUp(self):
        self.master = dict(start={'date': '2027-01-02'}, recurrence=['RRULE:FREQ=WEEKLY;COUNT=5'], etag='master')
        self.event = dict(recurringEventId='parent', originalStartTime={'date': '2027-01-16'},
                          start={'date': '2027-01-17'}, end={'date': '2027-01-18'})
        self.calls = []

    def call(self, method, target, fields=None, etag=None):
        self.calls.append((method, target, fields, etag))
        if method == 'get':
            return self.master
        if method == 'insert':
            return dict(id='new', etag='created')

    def test_reordered_rule_with_added_dates(self):
        self.master['recurrence'] = ['RDATE;VALUE=DATE:20270103,20270120', 'RRULE:COUNT=5;FREQ=WEEKLY']
        change_series(self.call, self.event, {'summary': 'Updated'})
        self.assertEqual(self.calls[1][2]['recurrence'], ['RRULE:FREQ=WEEKLY;COUNT=3', 'RDATE;VALUE=DATE:20270120'])
        self.assertEqual(self.calls[2][2]['recurrence'][-1], 'RDATE;VALUE=DATE:20270103')

    def test_shifted_exclusion_across_summer_time(self):
        self.master.update(start={'dateTime': '2027-03-01T16:00:00Z', 'timeZone': 'Europe/London'},
                           recurrence=['RRULE:FREQ=DAILY', 'EXDATE:20270329T150000Z'])
        self.event['originalStartTime'] = {'dateTime': '2027-03-22T16:00:00Z'}
        change_series(self.call, self.event, {'start': {'dateTime': '2027-03-22T17:00:00', 'timeZone': 'Europe/London'}})
        self.assertEqual(self.calls[1][2]['recurrence'][-1], 'EXDATE:20270329T160000Z')

    def test_first_occurrence_moves_skipped_dates_without_split(self):
        self.master['recurrence'].append('EXDATE;VALUE=DATE:20270109')
        self.event['originalStartTime'] = self.master['start']
        change_series(self.call, self.event, {'start': {'date': '2027-01-03'}})
        self.assertEqual(self.calls[1][0], 'patch')
        self.assertEqual(self.calls[1][2]['recurrence'][-1], 'EXDATE;VALUE=DATE:20270110')

    def test_multiple_patterns_rejected_before_writing(self):
        self.master['recurrence'].append('RRULE:FREQ=MONTHLY')
        with self.assertRaises(ValueError):
            change_series(self.call, self.event, {})
        self.assertEqual(len(self.calls), 1)

    def test_exclusions_before_rule_and_on_both_sides(self):
        self.master.update(start={'dateTime': '2026-12-18T16:00:00Z', 'timeZone': 'Europe/London'},
                           recurrence=['EXDATE;TZID=Europe/London:20261218T160000,20270105T160000',
                                       'RRULE:FREQ=DAILY'])
        self.event['originalStartTime'] = {'dateTime': '2027-01-02T16:00:00Z'}
        change_series(self.call, self.event, {'summary': 'New'})
        self.assertEqual(self.calls[1][2]['recurrence'],
                         ['RRULE:FREQ=DAILY', 'EXDATE;TZID=Europe/London:20270105T160000'])
        self.assertEqual(self.calls[2][2]['recurrence'],
                         ['RRULE:FREQ=DAILY;UNTIL=20270102T155959Z', 'EXDATE;TZID=Europe/London:20261218T160000'])

    def test_delete_following_preserves_all_day_exclusions(self):
        self.master['recurrence'].append('EXDATE;VALUE=DATE:20270109,20270123')
        change_series(self.call, self.event, None)
        self.assertEqual(self.calls[-1][2]['recurrence'],
                         ['RRULE:FREQ=WEEKLY;UNTIL=20270115', 'EXDATE;VALUE=DATE:20270109'])

    def test_moved_occurrence_uses_original_boundary_and_remaining_count(self):
        change_series(self.call, self.event, {'summary': 'New'})
        self.assertEqual(self.calls[1][2]['recurrence'], ['RRULE:FREQ=WEEKLY;COUNT=3'])
        self.assertEqual(self.calls[2], ('patch', 'parent', {'recurrence': ['RRULE:FREQ=WEEKLY;UNTIL=20270115']}, 'master'))

    def test_delete_from_first(self):
        self.event['originalStartTime'] = self.master['start']
        change_series(self.call, self.event, None)
        self.assertEqual(self.calls[-1], ('delete', 'parent', None, 'master'))

    def test_failed_trim_compensates_insert(self):
        def fail(method, *args):
            if method == 'patch':
                raise OSError()
            return self.call(method, *args)
        with self.assertRaises(ValueError):
            change_series(fail, self.event, {'summary': 'New'})
        self.assertEqual(self.calls[-1], ('delete', 'new', None, 'created'))

    def test_timed_delete_uses_utc(self):
        self.master.update(start={'dateTime': '2027-06-01T10:00:00+01:00'}, recurrence=['RRULE:FREQ=DAILY'])
        self.event['originalStartTime'] = {'dateTime': '2027-06-03T10:00:00+01:00'}
        change_series(self.call, self.event, None)
        self.assertEqual(self.calls[-1][2]['recurrence'], ['RRULE:FREQ=DAILY;UNTIL=20270603T085959Z'])


if __name__ == "__main__":
    unittest.main()
