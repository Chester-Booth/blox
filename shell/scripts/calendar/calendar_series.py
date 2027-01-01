"""Scope a Google Calendar change using the provider's original occurrence."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo


def split_dates(lines, zone, boundary, shift):
    """Keep each added or skipped date on its original side of the split."""
    before, after = [], []
    for line in lines:
        header, _, values = line.partition(':')
        name, *params = header.split(';')
        if name not in ('EXDATE', 'RDATE') or not values:
            raise ValueError('Edit this custom series in Google Calendar.')
        date_zone = zone
        for param in params:
            if param.startswith('TZID='):
                date_zone = ZoneInfo(param[5:])
            elif param not in ('VALUE=DATE', 'VALUE=DATE-TIME'):
                raise ValueError('Edit this custom series in Google Calendar.')
        groups = [[], []]
        for value in values.split(','):
            if 'T' in value:
                stamp = datetime.strptime(value.removesuffix('Z'), '%Y%m%dT%H%M%S')
                stamp = stamp.replace(tzinfo=timezone.utc if value.endswith('Z') else date_zone)
                if not boundary.tzinfo:
                    raise ValueError('Invalid timed exclusion for an all-day series.')
                earlier = stamp < boundary
                at_boundary = stamp == boundary
                if not earlier and shift:
                    # Shift in local wall time so skipped dates survive clock changes.
                    moved = (stamp.astimezone(zone) + shift).astimezone(stamp.tzinfo)
                    value = moved.strftime('%Y%m%dT%H%M%S') + ('Z' if value.endswith('Z') else '')
            else:
                day = datetime.strptime(value, '%Y%m%d').date()
                local_day = (boundary.astimezone(date_zone) if boundary.tzinfo else boundary).date()
                earlier = day < local_day
                at_boundary = day == local_day
                if not earlier and shift:
                    value = (day + ((boundary + shift).date() - boundary.date())).strftime('%Y%m%d')
            if name == 'RDATE' and at_boundary:
                raise ValueError('Choose a regular occurrence to change this series.')
            groups[0 if earlier else 1].append(value)
        for target, group in zip((before, after), groups):
            if group:
                target.append(header + ':' + ','.join(group))
    return before, after


def local_time(value, zone):
    stamp = datetime.fromisoformat(value['dateTime'])
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=ZoneInfo(value.get('timeZone') or zone.key))
    return stamp.astimezone(zone)


def split_rules(master, original, new_start=None):
    rules = master['recurrence']
    patterns = [line for line in rules if line.startswith('RRULE:')]
    if len(patterns) != 1:
        raise ValueError('Edit this custom series in Google Calendar.')
    start = master['start']
    timed = 'dateTime' in start
    zone = ZoneInfo(start.get('timeZone') or original.get('timeZone') or 'UTC')
    if timed:
        first = local_time(start, zone)
        boundary = local_time(original, zone)
    else:
        first = datetime.fromisoformat(start['date'])
        boundary = datetime.fromisoformat(original['date'])
    if boundary < first:
        raise ValueError('Series changed. Reopen the event.')
    extras = [line for line in rules if line != patterns[0]]
    shift = timedelta()
    if new_start and extras:
        if timed != ('dateTime' in new_start):
            raise ValueError('Change all-day status for series with exceptions in Google Calendar.')
        if timed:
            moved = local_time(new_start, zone)
            shift = moved - boundary
        else:
            shift = datetime.fromisoformat(new_start['date']) - boundary
    past, future = split_dates(extras, zone, boundary, shift)
    if boundary == first:
        return None, [patterns[0], *past, *future] if shift else rules
    parts = patterns[0][6:].split(';')
    freq = next((p for p in parts if p.startswith('FREQ=')), None)
    if not freq:
        raise ValueError('The series has no repeat frequency.')
    parts.remove(freq)
    parts.insert(0, freq)
    prefix = [p for p in parts if not p.startswith(('COUNT=', 'UNTIL='))]
    if timed:
        until = (boundary.astimezone(timezone.utc) - timedelta(seconds=1)).strftime('%Y%m%dT%H%M%SZ')
    else:
        until = (boundary - timedelta(days=1)).strftime('%Y%m%d')
    for i, part in enumerate(parts):
        if part.startswith('COUNT='):
            from dateutil.rrule import rrulestr
            count = int(part[6:])
            if count > 10000 or prefix[0] not in ('FREQ=DAILY', 'FREQ=WEEKLY', 'FREQ=MONTHLY', 'FREQ=YEARLY'):
                raise ValueError('Edit this custom series in Google Calendar.')
            prior = 0
            for occurrence in rrulestr(patterns[0], dtstart=first):
                if occurrence >= boundary:
                    break
                prior += 1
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
    original = instance['originalStartTime']
    new_start = changes.get('start') if changes is not None else None
    before, after = split_rules(master, original, new_start)
    if not before:
        if changes is None:
            return call('delete', parent, None, etag)
        if after != master['recurrence']:
            changes = dict(changes, recurrence=after)
        return call('patch', parent, changes, etag)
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
