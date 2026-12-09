class OccupancyFilter:
    """Keep one filter per parking bay across video frames."""

    def __init__(self):
        self.stable = None
        self.candidate = None
        self.count = 0

    def update(self, occupied):
        """Return 'initial' or 'changed' when a status is confirmed."""
        if occupied is None:
            self.candidate = None
            self.count = 0
            return None

        if occupied not in (0, 1):
            raise ValueError("Expected 0, 1, or None")

        if occupied == self.candidate:
            self.count += 1
        else:
            self.candidate = occupied
            self.count = 1

        if self.count < 3 or self.stable == occupied:
            return None

        event = "initial" if self.stable is None else "changed"
        self.stable = occupied
        return event


class RecentOccupancy:
    """Bounded manoeuvring allowance: bays occupied within the last
    `grace_samples` samples remain eligible for the loose strip match in
    find_occupied_bays, so a vehicle manoeuvring out of a bay keeps its
    assignment without previously-occupied bays staying eligible forever.

    This tracks *raw* per-frame occupancy, deliberately separate from the
    confirmed state held by OccupancyFilter.
    """

    def __init__(self, grace_samples=6):
        if type(grace_samples) is not int or grace_samples < 0:
            raise ValueError("grace_samples must be a non-negative integer")
        self.grace_samples = grace_samples
        self.sample = 0
        self._last_occupied = {}

    def update(self, occupied_bays):
        """Record one sample; `occupied_bays` is the raw occupied bay set."""
        self.sample += 1
        for bay in occupied_bays:
            self._last_occupied[bay] = self.sample
        cutoff = self.sample - self.grace_samples
        self._last_occupied = {bay: seen for bay, seen in self._last_occupied.items()
                               if seen >= cutoff}

    def eligible(self):
        """Bays whose most recent raw occupancy is within the grace period."""
        return set(self._last_occupied)


if __name__ == "__main__":
    bay = OccupancyFilter()
    samples = [0, 0, 0, 1, 0, 1, 1, 1, 1, 0, 0, 0]

    for frame, prediction in enumerate(samples, start=1):
        event = bay.update(prediction)
        if event:
            status = "occupied" if bay.stable else "empty"
            print(f"Frame {frame}: A03 | {event} | {status}")