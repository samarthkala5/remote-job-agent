"""Regression tests: boards with published fetch limits are not asked too often."""

import io
import os
import time

import pytest

from shared import job_boards


@pytest.fixture
def calls(monkeypatch, tmp_path):
    seen = []

    def fake_urlopen(request, timeout=0):
        seen.append(request.full_url)
        return io.BytesIO(b'{"jobs": []}')

    monkeypatch.setattr(job_boards, "urlopen", fake_urlopen)
    monkeypatch.setattr(job_boards, "CACHE_DIR", tmp_path)
    return seen


@pytest.mark.parametrize("url", [job_boards.REMOTIVE, job_boards.JOBICY + "?count=50"])
def test_second_run_is_served_from_disk(calls, url):
    assert job_boards._read(url, 1) == job_boards._read(url, 1)
    assert calls == [url]


def test_refetches_after_the_interval(calls, tmp_path):
    job_boards._read(job_boards.REMOTIVE, 1)
    old = time.time() - 7 * 3600
    for f in tmp_path.iterdir():
        os.utime(f, (old, old))
    job_boards._read(job_boards.REMOTIVE, 1)
    assert len(calls) == 2


def test_other_sources_are_not_cached(calls):
    job_boards._read(job_boards.ARBEITNOW, 1)
    job_boards._read(job_boards.ARBEITNOW, 1)
    assert len(calls) == 2


def test_intervals_match_published_limits():
    assert 24 * 3600 / job_boards.MIN_INTERVAL[job_boards.REMOTIVE] <= 4
    assert job_boards.MIN_INTERVAL[job_boards.JOBICY] >= 3600
