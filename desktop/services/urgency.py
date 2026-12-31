"""The order incidents are shown in."""

PRIORITIES = ["Critical", "High", "Medium", "Low"]


def urgency(incident):
    """Most urgent first, then longest waiting."""

    priority = incident["priority"]
    # An unknown priority goes to the top, where it will be noticed
    rank = PRIORITIES.index(priority) if priority in PRIORITIES else -1

    return rank, incident["id"]


def open_first(incident):
    """Open incidents by urgency, then closed ones with the newest first."""

    if incident["status"] == "Closed":
        return 1, -incident["id"], 0

    return 0, *urgency(incident)
