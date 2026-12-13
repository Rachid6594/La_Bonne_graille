from apps.core.repositories import StatsRepository


class StatsService:
    def __init__(self, repository: StatsRepository | None = None) -> None:
        self.repository = repository or StatsRepository()

    def dashboard(self) -> dict:
        return self.repository.dashboard()
