import argparse

from database import get_recent_activity


def _one_line(value: object) -> str:
    cleaned = "".join(
        character if character.isprintable() else " "
        for character in str(value or "-")
    )
    return " ".join(cleaned.split())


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
    args = parser.parse_args()
    if not 1 <= args.limit <= 500:
        parser.error("--limit harus antara 1 dan 500.")

    rows = get_recent_activity(
        args.limit,
        oldest_first=args.order == "terlama",
    )
    if not rows:
        print("Belum ada riwayat aktivitas.")
        return

    for row in rows:
        actor_id = row["telegram_user_id"] or "-"
        actor_name = _one_line(row["telegram_name"])
        username = row["telegram_username"]
        actor = f"ID {actor_id} | {actor_name}"
        if username:
            actor += f" (@{_one_line(username)})"

        target_id = row["target_id"]
        target = f" | target ID {target_id}" if target_id is not None else ""
        timestamp = row["created_at"].strftime("%Y-%m-%d %H:%M:%S")
        print(
            f"{timestamp} | {actor} | {_one_line(row['action'])}"
            f"{target} | {_one_line(row['outcome'])}"
        )


if __name__ == "__main__":
    main()
