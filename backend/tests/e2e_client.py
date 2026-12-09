"""E2E SSE client: subscribes to /bays/{id}/events, records events with
arrival wall-times, prints the stream, and checks timeline pacing.

Usage: python e2e_client.py <base_url> <location_id> <out_json> [timeout]
"""
import json
import sys
import time
import urllib.request


def stream(base_url: str, location_id: int, timeout: float):
    url = f"{base_url}/bays/{location_id}/events"
    started = time.monotonic()
    events = []
    request = urllib.request.Request(url, headers={"Accept": "text/event-stream"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        event_name = None
        for raw in response:
            line = raw.decode().rstrip("\n")
            if line.startswith("event: "):
                event_name = line[len("event: "):]
            elif line.startswith("data: ") and event_name:
                payload = json.loads(line[len("data: "):])
                events.append({"event": event_name, "payload": payload,
                               "arrived_after_s": round(time.monotonic() - started, 2)})
                if event_name in ("done", "error"):
                    break
    return events


def main():
    base_url, location_id, out_path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    timeout = float(sys.argv[4]) if len(sys.argv) > 4 else 90.0
    events = stream(base_url, location_id, timeout)
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(events, handle, indent=1)
    print(f"{len(events)} events -> {out_path}")
    for entry in events:
        payload = entry["payload"]
        if entry["event"] in ("initial", "changed"):
            lag = abs(entry["arrived_after_s"] - payload["seconds"])
            print(f"  {entry['event']:8s} {payload['bay']:4s} {payload['status']:8s} "
                  f"@{payload['seconds']:5.1f}s video, arrived {entry['arrived_after_s']:5.1f}s "
                  f"after connect (lag {lag:4.1f}s)")
        else:
            print(f"  {entry['event']:8s} arrived {entry['arrived_after_s']:5.1f}s after connect")
    # Pacing check: occupancy events arrive near their video timestamp.
    bad = [e for e in events if e["event"] in ("initial", "changed")
           and abs(e["arrived_after_s"] - e["payload"]["seconds"]) > 1.5]
    print(f"pacing violations (>1.5s): {len(bad)}")
    print(f"last event: {events[-1]['event']}")


if __name__ == "__main__":
    main()
