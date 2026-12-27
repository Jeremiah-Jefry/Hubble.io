from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import StatementError

from app.db.types import UTCDateTime, utcnow


def test_utcnow_is_aware_utc():
    now = utcnow()
    assert now.tzinfo is not None
    assert now.utcoffset().total_seconds() == 0


def test_utc_datetime_process_bind_param_rejects_naive():
    utc_dt = UTCDateTime()
    with pytest.raises(ValueError):
        utc_dt.process_bind_param(datetime(2026, 1, 1, 12, 0), None)


def test_utc_datetime_process_bind_param_converts_to_utc():
    utc_dt = UTCDateTime()
    aware = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    assert utc_dt.process_bind_param(aware, None) == aware


def test_utc_datetime_process_result_value_attaches_utc():
    utc_dt = UTCDateTime()
    result = utc_dt.process_result_value(datetime(2026, 1, 1, 12, 0), None)
    assert result.tzinfo == UTC


def test_utc_datetime_round_trip_in_db(client):
    _, SessionLocal = client
    from sqlalchemy import Column, Integer

    from app.db.base import Base
    from app.db.types import UTCDateTime

    class Sample(Base):
        __tablename__ = "utc_sample"
        id = Column(Integer, primary_key=True)
        at = Column(UTCDateTime)

    engine = SessionLocal.kw["bind"]
    Base.metadata.create_all(engine, tables=[Sample.__table__])
    try:
        with SessionLocal() as db:
            value = datetime(2026, 6, 1, 10, 30, tzinfo=UTC)
            db.add(Sample(at=value))
            db.commit()
        with SessionLocal() as db:
            saved = db.query(Sample).first()
            assert saved.at.tzinfo is not None
            assert saved.at.utcoffset().total_seconds() == 0
            assert saved.at == value
        with SessionLocal() as db:
            with pytest.raises(StatementError):
                db.add(Sample(at=datetime(2026, 6, 1, 10, 30)))
                db.commit()
            db.rollback()
    finally:
        Base.metadata.drop_all(engine, tables=[Sample.__table__])
