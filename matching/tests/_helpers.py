import copy

from matching.repository import InMemoryRepository
from matching import tools


def fresh_repo(mutate=None):
    repo = InMemoryRepository.from_json()
    if mutate:
        data = copy.deepcopy(repo.data)
        mutate(data)
        repo = InMemoryRepository(data)
    tools.configure(repo)
    return repo


def ids(rows):
    return {r["provider_id"] for r in rows}
