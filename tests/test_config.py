from __future__ import annotations

from dataclasses import replace

import pytest

from app.config import settings


def test_chunk_overlap_must_be_smaller_than_chunk_size():
    with pytest.raises(ValueError, match="chunk_overlap"):
        replace(settings, chunk_size=500, chunk_overlap=500)


def test_chunk_size_has_a_safe_upper_bound():
    with pytest.raises(ValueError, match="chunk_size"):
        replace(settings, chunk_size=10_001)


def test_llm_timeout_has_a_safe_upper_bound():
    with pytest.raises(ValueError, match="llm_timeout_seconds"):
        replace(settings, llm_timeout_seconds=301)


def test_zero_chunk_overlap_is_supported():
    updated = replace(settings, chunk_overlap=0)
    assert updated.chunk_overlap == 0
