from datetime import datetime


def local(timestamp):
    """A timestamp from the server, in this computer's time zone."""

    return datetime.fromisoformat(timestamp).astimezone()


def local_time(timestamp):
    return local(timestamp).strftime("%H:%M:%S") if timestamp else ""


def local_date_time(timestamp):
    return local(timestamp).strftime("%Y-%m-%d %H:%M")


def duration(seconds):
    if seconds is None:
        return "–"

    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)

    if hours:
        return f"{hours} h {minutes:02} min"

    return f"{minutes} min {seconds:02} s"
