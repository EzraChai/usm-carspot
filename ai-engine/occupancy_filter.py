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


if __name__ == "__main__":
    bay = OccupancyFilter()
    samples = [0, 0, 0, 1, 0, 1, 1, 1, 1, 0, 0, 0]

    for frame, prediction in enumerate(samples, start=1):
        event = bay.update(prediction)
        if event:
            status = "occupied" if bay.stable else "empty"
            print(f"Frame {frame}: A03 | {event} | {status}")