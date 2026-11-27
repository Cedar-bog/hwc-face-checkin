import os


def main() -> None:
    enabled = os.environ.get("CLOUD_INIT_ENABLED", "0") == "1"
    if not enabled:
        print("cloud init disabled, skip")
        return

    raise SystemExit("cloud init is not implemented yet")


if __name__ == "__main__":
    main()
