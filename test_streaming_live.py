"""
Live Webull Streaming (MQTT) Test Script (Read-Only)

Connects, subscribes to a couple of symbols, and confirms real-time
quote/snapshot/tick messages actually arrive within a timeout window.
"""

import asyncio
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from itl_webull import (
    TimeframeEnum,
    WebullHistoricalClient,
    WebullStreamingClient,
)

RUN_SECONDS = 25
SYMBOLS = ["AAPL", "TSLA"]

received = {"quotes": 0, "snapshots": 0, "ticks": 0, "errors": [], "gauges": 0}


def on_connect(client, api_client, session_id):
    print(f"[connect] session={session_id}")


def on_subscribe(client, api_client, session_id):
    print(f"[subscribe] confirmed session={session_id}")


def on_quotes(topic, quotes):
    received["quotes"] += len(quotes)
    for q in quotes[:1]:
        print(f"[quote]    topic={topic} {q.symbol} price={q.price} bid={q.bid} ask={q.ask} vol={q.volume}")


def on_snapshot(topic, snaps):
    received["snapshots"] += len(snaps)
    for s in snaps[:1]:
        print(f"[snapshot] topic={topic} {s.symbol} price={s.price} vol={s.volume}")


def on_error(message):
    received["errors"].append(message)
    print(f"[error]    {message}")


def on_volume_gauge(reading):
    received["gauges"] += 1
    print(
        f"[gauge]    {reading.symbol} {reading.gauge_pct}% -> {reading.zone} "
        f"(needle={reading.needle_degrees} deg, vol={reading.current_volume:,}, "
        f"5d_avg={int(reading.avg_volume_5d) if reading.avg_volume_5d else 'NA'}, "
        f"20d_avg={int(reading.avg_volume_20d) if reading.avg_volume_20d else 'NA'})"
    )


def main():
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

    app_key = os.getenv("WEBULL_APP_KEY", "").strip()
    app_secret = os.getenv("WEBULL_APP_SECRET", "").strip()
    region = os.getenv("WEBULL_REGION", "eu").strip().lower() or "eu"

    if not app_key or not app_secret:
        print("Missing WEBULL_APP_KEY/WEBULL_APP_SECRET (.env or env vars).")
        sys.exit(1)

    print(f"Connecting to Webull MQTT stream (region={region}), subscribing to {SYMBOLS}...")

    stream = WebullStreamingClient(
        app_key,
        app_secret,
        session_id=f"itl-webull-streaming-test-{int(time.time())}",
        region=region,
        # NOTE: the SDK's built-in "eu" region endpoint table points MQTT
        # streaming at "data-api.webull.eu", which does not exist in DNS.
        # Per official docs (https://developer.webull.eu/apis/llms.txt),
        # the real production Market Data Streaming host is
        # "data-api.webull.com" for all regions including EU.
        mqtt_endpoint="data-api.webull.com",
    )
    stream.on_connect_success = on_connect
    stream.on_subscribe_success = on_subscribe
    stream.on_quotes_message = on_quotes
    stream.on_snapshot_message = on_snapshot
    stream.on_error = on_error
    stream.on_volume_gauge = on_volume_gauge

    # Fetch a 20-day daily-volume baseline per symbol via HTTP, then register
    # it so every streaming quote/snapshot tick recomputes the speedometer
    # gauge live (see WebullStreamingClient.track_volume_gauge).
    historical = WebullHistoricalClient(app_key, app_secret, region=region)

    async def _load_baselines():
        for symbol in SYMBOLS:
            bars = await historical.get_bars(symbol, TimeframeEnum.D1, days=20, limit=20)
            if bars:
                stream.track_volume_gauge(symbol, bars)
                print(f"Loaded {len(bars)}-day volume baseline for {symbol}")
            else:
                print(f"No baseline bars for {symbol}; gauge will be skipped")

    asyncio.run(_load_baselines())

    stream.subscribe(SYMBOLS, types=["QUOTE", "SNAPSHOT"])

    import threading

    t = threading.Thread(target=stream.start_streaming, daemon=True)
    t.start()

    print(f"Listening for {RUN_SECONDS}s...")
    time.sleep(RUN_SECONDS)

    stream.stop_streaming()

    print("\n--- Summary ---")
    print(f"Quotes received:    {received['quotes']}")
    print(f"Snapshots received: {received['snapshots']}")
    print(f"Gauge updates:      {received['gauges']}")
    print(f"Errors:             {len(received['errors'])}")

    if received["quotes"] == 0 and received["snapshots"] == 0:
        print("\n❌ No streaming data received within timeout.")
        sys.exit(1)
    else:
        print("\n✅ Streaming data confirmed working.")


if __name__ == "__main__":
    main()
