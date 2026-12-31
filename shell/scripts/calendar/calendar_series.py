"""Scope a Google Calendar change using the provider's original occurrence."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo


def split_rules(master, original):
    rules = master['recurrence']
    if len(rules) != 1 or not rules[0].startswith('RRULE:FREQ='):
        raise ValueError('Edit this custom series in Google Calendar.')
    start = master['start']
    timed = 'dateTime' in start
    key = 'dateTime' if timed else 'date'
    first = datetime.fromisoformat(start[key])
    boundary = datetime.fromisoformat(original[key])
    if boundary < first:
        raise ValueError('Series changed. Reopen the event.')
    if boundary == first:
        return None, rules
    parts = rules[0][6:].split(';')
    prefix = [p for p in parts if not p.startswith(('COUNT=', 'UNTIL='))]
    if timed:
        until = (boundary.astimezone(timezone.utc) - timedelta(seconds=1)).strftime('%Y%m%dT%H%M%SZ')
    else:
        until = (boundary - timedelta(days=1)).strftime('%Y%m%d')
    for i, part in enumerate(parts):
        if part.startswith('COUNT='):
            from dateutil.rrule import rrulestr
            count = int(part[6:])
            if timed:
                first = first.astimezone(ZoneInfo(start['timeZone']))
            if count > 10000 or prefix[0] not in ('FREQ=DAILY', 'FREQ=WEEKLY', 'FREQ=MONTHLY', 'FREQ=YEARLY'):
                raise ValueError('Edit this custom series in Google Calendar.')
            prior = sum(1 for occurrence in rrulestr(rules[0], dtstart=first) if occurrence < boundary)
            if not 0 < prior < count:
                raise ValueError('Series changed. Reopen the event.')
            parts[i] = f'COUNT={count - prior}'
    return ['RRULE:' + ';'.join(prefix + ['UNTIL=' + until])], ['RRULE:' + ';'.join(parts)]


def change_series(call, instance, changes):
    """Use None for deletion. Never accept a parent ID from the client."""
    parent = instance['recurringEventId']
    master = call('get', parent)
    if (master.get('attendees') or master.get('locked') or master.get('conferenceData')
            or master.get('eventType', 'default') != 'default'):
        raise ValueError('Change shared or special series in Google Calendar.')
    etag = master['etag']
    before, after = split_rules(master, instance['originalStartTime'])
    if not before:
        return call('delete', parent, None, etag) if changes is None else call('patch', parent, changes, etag)
    if changes is None:
        return call('patch', parent, {'recurrence': before}, etag)

    fields = ('summary', 'description', 'location', 'colorId', 'visibility', 'transparency',
              'reminders', 'extendedProperties', 'source', 'attachments')
    future = {k: master[k] for k in fields if k in master}
    for key in ('start', 'end'):
        future[key] = instance[key]
    future.update(changes)
    for key in ('start', 'end'):
        if 'dateTime' in future[key] and not future[key].get('timeZone'):
            future[key] = dict(future[key], timeZone=master['start'].get('timeZone') or 'Europe/London')
    future.update(id=uuid4().hex, recurrence=after, attendees=[])
    # Create first so a rejected insert cannot truncate the original series.
    created = call('insert', None, future)
    try:
        call('patch', parent, {'recurrence': before}, etag)
    except Exception as exc:
        # A timeout can mean the patch succeeded. Verify before rolling back.
        try:
            current = call('get', parent)
            if current['recurrence'] == before:
                return created
            if current['recurrence'] == master['recurrence']:
                call('delete', created['id'], None, created['etag'])
        except Exception:
            pass
        raise ValueError('Series changed during save. Check Google Calendar before retrying.') from exc
    return created
