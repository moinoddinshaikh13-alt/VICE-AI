"""Windows entrypoint for VICE's optional background workflow queue."""
from vice.scheduler_worker import main


if __name__ == "__main__":
    main()
