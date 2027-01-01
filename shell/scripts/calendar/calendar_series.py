"""Scope a Google Calendar change using the provider's original occurrence."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo


def split_exclusions(lines, start, boundary):
    """Keep each skipped occurrence on its original side of the split."""
    before, after = [], []
    for line in lines:
        header, _, values = line.partition(':')
        name, *params = header.split(';')
        if name != 'EXDATE' or not values:
            raise ValueError('Edit this custom series in Google Calendar.')
        zone = start.get('timeZone', 'UTC')
        for param in params:
            if param.startswith('TZID='):
                zone = param[5:]
            elif param not in ('VALUE=DATE', 'VALUE=DATE-TIME'):
                raise ValueError('Edit this custom series in Google Calendar.')
        groups = [[], []]
        for value in values.split(','):
            if 'T' in value:
                stamp = datetime.strptime(value.removesuffix('Z'), '%Y%m%dT%H%M%S')
                stamp = stamp.replace(tzinfo=timezone.utc if value.endswith('Z') else ZoneInfo(zone))
                if not boundary.tzinfo:
                    raise ValueError('Invalid timed exclusion for an all-day series.')
                earlier = stamp < boundary
            else:
                day = datetime.strptime(value, '%Y%m%d').date()
                earlier = day < (boundary.astimezone(ZoneInfo(zone)) if boundary.tzinfo else boundary).date()
            groups[0 if earlier else 1].append(value)
        for target, group in zip((before, after), groups):
            if group:
                target.append(header + ':' + ','.join(group))
    return before, after


def split_rules(master, original):
    rules = master['recurrence']
    patterns = [line for line in rules if line.startswith('RRULE:')]
    if len(patterns) != 1 or not patterns[0].startswith('RRULE:FREQ='):
        raise ValueError('Edit this custom series in Google Calendar.')
    start = master['start']
    timed = 'dateTime' in start
    key = 'dateTime' if timed else 'date'
    first = datetime.fromisoformat(start[key])
    boundary = datetime.fromisoformat(original[key])
    if boundary < first:
        raise ValueError('Series changed. Reopen the event.')
    past, future = split_exclusions([line for line in rules if line != patterns[0]], start, boundary)
    if boundary == first:
        return None, rules
    parts = patterns[0][6:].split(';')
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
            prior = sum(1 for occurrence in rrulestr(patterns[0], dtstart=first) if occurrence < boundary)
            if not 0 < prior < count:
                raise ValueError('Series changed. Reopen the event.')
            parts[i] = f'COUNT={count - prior}'
    return ['RRULE:' + ';'.join(prefix + ['UNTIL=' + until]), *past], ['RRULE:' + ';'.join(parts), *future]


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
