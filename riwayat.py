import argparse
from datetime import timedelta, timezone
import time

from database import get_activity_updates, get_recent_activity

WIB = timezone(timedelta(hours=7), name="WIB")


def _one_line(value: object) -> str:
    cleaned = "".join(
        character if character.isprintable() else " "
        for character in str(value or "-")
    )
    return " ".join(cleaned.split())


def _print_activity(row: dict[str, object]) -> None:
    actor_id = row["telegram_user_id"] or "-"
    actor_name = _one_line(row["telegram_name"])
    username = row["telegram_username"]
    actor = f"Telegram ID {actor_id} | {actor_name}"
    if username:
        actor += f" (@{_one_line(username)})"

    target_id = row["target_id"]
    target = f" | target ID {target_id}" if target_id is not None else ""
    created_at = row["created_at"]
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    else:
        created_at = created_at.astimezone(timezone.utc)
    timestamp = created_at.astimezone(WIB).strftime("%Y-%m-%d %H:%M:%S WIB")
    print(
        f"{timestamp} | {actor} | {_one_line(row['action'])}"
        f"{target} | {_one_line(row['outcome'])}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Tampilkan riwayat aktivitas Telegram terbaru."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Jumlah aktivitas yang ditampilkan (1-500; default: 20).",
    )
    parser.add_argument(
        "--order",
        choices=("terbaru", "terlama"),
        default="terbaru",
        help="Urutan waktu aktivitas (default: terbaru).",
    )
    parser.add_argument(
        "-f",
        "--follow",
        action="store_true",
        help="Tampilkan aktivitas baru terus-menerus (periksa setiap 2 detik).",
    )
    args = parser.parse_args()
    if not 1 <= args.limit <= 500:
        parser.error("--limit harus antara 1 dan 500.")
    if args.follow and args.order != "terbaru":
        parser.error("--follow tidak dapat digabung dengan --order terlama.")

    rows = get_recent_activity(
        args.limit,
        oldest_first=args.order == "terlama",
    )
    if not rows:
        print("Belum ada riwayat aktivitas.")
        if not args.follow:
            return
    else:
        displayed_rows = list(reversed(rows)) if args.follow else rows
        for row in displayed_rows:
            _print_activity(row)

    if args.follow:
        last_id = max((int(row["id"]) for row in rows), default=0)
        pending_outcomes = {
            int(row["id"]): row["outcome"]
            for row in rows
            if row["outcome"] == "started"
        }
        pending_ids = set(pending_outcomes)
        try:
            while True:
                updates = get_activity_updates(last_id, pending_ids)
                for row in updates:
                    activity_id = int(row["id"])
                    outcome = row["outcome"]
                    is_new = activity_id > last_id
                    if is_new or pending_outcomes.get(activity_id) != outcome:
                        _print_activity(row)
                    if outcome == "started":
                        pending_outcomes[activity_id] = outcome
                        pending_ids.add(activity_id)
                    else:
                        pending_outcomes.pop(activity_id, None)
                        pending_ids.discard(activity_id)
                    last_id = max(last_id, activity_id)
                time.sleep(2)
        except KeyboardInterrupt:
            print("\nBerhenti mengikuti riwayat aktivitas.")


if __name__ == "__main__":
    main()
