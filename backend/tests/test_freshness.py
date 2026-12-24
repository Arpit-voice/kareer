from contextlib import contextmanager
from app.ingest import seed_india
from app.ingest.sources import Posting


def test_refresh_updates_seen_jobs_and_closes_missing_only_after_success(monkeypatch):
    calls = []

    class Conn:
        def execute(self, sql, values):
            calls.append((sql, values))

    @contextmanager
    def connect():
        yield Conn()

    def ok(_client, token, name):
        return [Posting('greenhouse', '123', name, 'Engineer', 'Bengaluru, India', False, '', 'https://example.com/job', 'Job description')]

    def failure(_client, token, name):
        raise RuntimeError('temporarily unavailable')

    monkeypatch.setattr(seed_india, 'COMPANIES', [('greenhouse', 'ok', 'Good'), ('lever', 'bad', 'Failed')])
    monkeypatch.setattr(seed_india, 'FETCHERS', {'greenhouse': ok, 'lever': failure})
    monkeypatch.setattr(seed_india.db, 'connect', connect)
    seed_india.seed_if_empty()
    assert any('on conflict' in sql.lower() and 'last_seen_at = now()' in sql.lower() for sql, _ in calls)
    closes = [(sql, values) for sql, values in calls if 'update jobs set closed_at' in sql.lower()]
    assert len(closes) == 1
    assert closes[0][1] == ('greenhouse', 'Good', ['123'])
