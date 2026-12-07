"""Pytest fixtures for isolated PostgreSQL repository tests and FastAPI TestClient safety nets."""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.database import DATABASE_URL
from app.dependencies import get_etl_service
from app.database import get_db
from app.main import create_app
from app.models import Base, Country, Indicator, Observation, Sex, Source
from app.repositories.observation_repository import ObservationRepository


def _test_database_url() -> str:
    return os.getenv("TEST_DATABASE_URL", DATABASE_URL)


@pytest.fixture(scope="session")
def pg_test_schema() -> Iterator[tuple[Engine, str]]:
    """Create a disposable PostgreSQL schema for the test session and drop it at teardown."""
    engine = create_engine(_test_database_url(), pool_pre_ping=True)
    schema_name = f"test_{secrets.token_hex(4)}"

    try:
        with engine.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema_name}"'))
    except OperationalError as exc:
        engine.dispose()
        pytest.skip(f"PostgreSQL test database unreachable: {exc}")

    try:
        with engine.begin() as conn:
            conn.execute(text(f'SET search_path TO "{schema_name}"'))
            Base.metadata.create_all(bind=conn)
        yield engine, schema_name
    finally:
        with engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
        engine.dispose()


@pytest.fixture()
def db_session(pg_test_schema: tuple[Engine, str]) -> Iterator[Session]:
    """Provide a PostgreSQL session scoped to the temporary schema, rolled back after each test."""
    engine, schema_name = pg_test_schema
    connection = engine.connect()
    transaction = connection.begin()
    connection.execute(text(f'SET search_path TO "{schema_name}"'))

    session_factory = sessionmaker(bind=connection, autoflush=False, autocommit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def seeded_session(db_session: Session) -> Session:
    """Seed 4 countries, 2 indicators, and 9 observations into the isolated test schema."""
    who = Source(name="WHO GHO", url="https://ghoapi.azureedge.net/api/")
    wb = Source(name="World Bank", url="https://api.worldbank.org/v2/")
    db_session.add_all([who, wb])
    db_session.flush()

    countries = [
        Country(iso3="FRA", iso2="FR", name="France", region="Europe & Central Asia", subregion=None, income_group="High income"),
        Country(iso3="KEN", iso2="KE", name="Kenya", region="Sub-Saharan Africa", subregion="East Africa", income_group="Lower middle income"),
        Country(iso3="NGA", iso2="NG", name="Nigeria", region="Sub-Saharan Africa", subregion="West Africa", income_group="Lower middle income"),
        Country(iso3="ROU", iso2="RO", name="Romania", region="Europe & Central Asia", subregion=None, income_group="High income"),
    ]
    db_session.add_all(countries)
    db_session.flush()

    ind_inc = Indicator(
        code="MALARIA_EST_INCIDENCE",
        name="Malaria incidence (estimate)",
        unit="cases per 1,000 population at risk per year",
        category="burden",
        source_id=who.source_id,
    )
    ind_gdp = Indicator(
        code="NY.GDP.PCAP.CD",
        name="GDP per capita",
        unit="current US$",
        category="socioeconomic",
        source_id=wb.source_id,
    )
    db_session.add_all([ind_inc, ind_gdp])
    db_session.flush()

    # 9 observations across 4 countries, 2 indicators, and all 3 Sex codes (BTSX, MLE, FMLE).
    # Note: ROU has exactly one MLE row so Task 3.3's `sex=MLE&country=ROU` test is exact.
    observations = [
        Observation(country_iso3="FRA", indicator_id=ind_gdp.indicator_id, year=2020, sex=Sex.BOTH.value, value=Decimal("39030.3600")),
        Observation(country_iso3="KEN", indicator_id=ind_inc.indicator_id, year=2022, sex=Sex.BOTH.value, value=Decimal("65.4000"), value_low=Decimal("42.0000"), value_high=Decimal("95.0000")),
        Observation(country_iso3="KEN", indicator_id=ind_inc.indicator_id, year=2021, sex=Sex.BOTH.value, value=Decimal("68.2000")),
        Observation(country_iso3="KEN", indicator_id=ind_gdp.indicator_id, year=2022, sex=Sex.BOTH.value, value=Decimal("2099.3000")),
        Observation(country_iso3="NGA", indicator_id=ind_inc.indicator_id, year=2022, sex=Sex.BOTH.value, value=Decimal("299.0000"), value_low=Decimal("215.0000"), value_high=Decimal("405.0000"), is_outlier=True),
        Observation(country_iso3="NGA", indicator_id=ind_inc.indicator_id, year=2020, sex=Sex.BOTH.value, value=Decimal("304.3700")),
        Observation(country_iso3="NGA", indicator_id=ind_gdp.indicator_id, year=2022, sex=Sex.BOTH.value, value=Decimal("2162.6300")),
        Observation(country_iso3="ROU", indicator_id=ind_gdp.indicator_id, year=2020, sex=Sex.MALE.value, value=Decimal("13000.0000")),
        Observation(country_iso3="ROU", indicator_id=ind_gdp.indicator_id, year=2020, sex=Sex.FEMALE.value, value=Decimal("12500.0000")),
    ]
    db_session.add_all(observations)
    db_session.flush()
    return db_session


@pytest.fixture()
def repository(seeded_session: Session) -> ObservationRepository:
    """ObservationRepository bound to the seeded, transaction-rolled-back test session."""
    return ObservationRepository(seeded_session)


@pytest.fixture()
def app() -> FastAPI:
    """FastAPI app with safety-net dependency overrides preventing accidental real DB/ETL access."""
    application = create_app()

    def _forbid_db():
        pytest.fail("Test reached real get_db() without overriding get_observation_service/get_db")

    def _forbid_etl():
        pytest.fail("Test reached real get_etl_service() without overriding it")

    application.dependency_overrides[get_db] = _forbid_db
    application.dependency_overrides[get_etl_service] = _forbid_etl
    return application


@pytest.fixture()
def client(app: FastAPI) -> Iterator[TestClient]:
    """FastAPI TestClient wrapped with safety-net overrides."""
    with TestClient(app) as test_client:
        yield test_client
