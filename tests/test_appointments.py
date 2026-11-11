from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db

from app.models import (
    GroomingRecord,
    MedicationRecord,
    VaccineRecord,
)


def utc_today():
    return datetime.now(timezone.utc).date()


def test_upcoming_combines_and_orders_records(
    client,
    user_factory,
    pet_factory,
    auth_headers,
    vaccine_factory,
    medication_factory,
):
    user = user_factory()
    pet = pet_factory(user, name="Luna")
    vaccine = vaccine_factory(name="V8")
    medication = medication_factory(name="Antipulgas")
    today = utc_today()
    later = today + timedelta(days=5)

    vaccine_record = VaccineRecord(
        pet_id=pet.id,
        vaccine_id=vaccine.id,
        administered_date=today - timedelta(days=30),
        next_dose_date=later,
    )
    medication_record = MedicationRecord(
        pet_id=pet.id,
        medication_id=medication.id,
        dosage="1 comprimido",
        administration_date=today,
        next_dose_date=today + timedelta(days=2),
    )
    grooming_record = GroomingRecord(
        pet_id=pet.id,
        service_type="Banho e tosa",
        service_date=datetime.now(timezone.utc),
        next_appointment_date=today + timedelta(days=1),
    )
    db.session.add_all([vaccine_record, medication_record, grooming_record])
    db.session.flush()

    response = client.get(
        "/api/appointments/upcoming",
        headers=auth_headers(user),
    )

    assert response.status_code == 200
    appointments = response.get_json()
    assert [item["type"] for item in appointments] == [
        "grooming",
        "medication",
        "vaccine",
    ]
    assert [item["date"] for item in appointments] == [
        (today + timedelta(days=1)).isoformat(),
        (today + timedelta(days=2)).isoformat(),
        later.isoformat(),
    ]
    assert appointments[0] == {
        "type": "grooming",
        "title": "Banho e tosa",
        "date": (today + timedelta(days=1)).isoformat(),
        "pet_id": pet.id,
        "pet_name": "Luna",
        "record_id": grooming_record.id,
    }


def test_days_filters_future_appointments(
    client, user_factory, pet_factory, auth_headers, vaccine_factory
):
    user = user_factory()
    pet = pet_factory(user)
    today = utc_today()
    vaccine_catalog = vaccine_factory(name="Vacina futura")
    vaccine = VaccineRecord(
        pet_id=pet.id,
        vaccine_id=vaccine_catalog.id,
        administered_date=today,
        next_dose_date=today + timedelta(days=10),
    )
    db.session.add(vaccine)
    db.session.flush()

    response = client.get(
        "/api/appointments/upcoming?days=5",
        headers=auth_headers(user),
    )

    assert response.status_code == 200
    assert response.get_json() == []


def test_include_overdue_adds_only_last_30_days(
    client, user_factory, pet_factory, auth_headers, vaccine_factory
):
    user = user_factory()
    pet = pet_factory(user)
    vaccine = vaccine_factory()
    today = utc_today()

    records = [
        VaccineRecord(
            pet_id=pet.id,
            vaccine_id=vaccine.id,
            administered_date=today - timedelta(days=40),
            next_dose_date=today - timedelta(days=10),
        ),
        VaccineRecord(
            pet_id=pet.id,
            vaccine_id=vaccine.id,
            administered_date=today - timedelta(days=50),
            next_dose_date=today - timedelta(days=31),
        ),
    ]
    second_vaccine = vaccine_factory()
    records.append(
        VaccineRecord(
            pet_id=pet.id,
            vaccine_id=second_vaccine.id,
            administered_date=today - timedelta(days=10),
            next_dose_date=today + timedelta(days=3),
        )
    )
    db.session.add_all(records)
    db.session.flush()

    default_response = client.get(
        "/api/appointments/upcoming?days=5",
        headers=auth_headers(user),
    )
    include_response = client.get(
        "/api/appointments/upcoming?days=5&include_overdue=true",
        headers=auth_headers(user),
    )

    assert default_response.status_code == 200
    assert [item["date"] for item in default_response.get_json()] == [
        (today + timedelta(days=3)).isoformat(),
    ]
    assert [item["date"] for item in include_response.get_json()] == [
        (today - timedelta(days=10)).isoformat(),
        (today + timedelta(days=3)).isoformat(),
    ]


def test_upcoming_is_isolated_by_user(
    client, user_factory, pet_factory, auth_headers, vaccine_factory
):
    owner = user_factory()
    other_user = user_factory()
    pet = pet_factory(owner)
    vaccine = vaccine_factory()
    db.session.add(
        VaccineRecord(
            pet_id=pet.id,
            vaccine_id=vaccine.id,
            administered_date=utc_today(),
            next_dose_date=utc_today() + timedelta(days=1),
        )
    )
    db.session.flush()

    response = client.get(
        "/api/appointments/upcoming",
        headers=auth_headers(other_user),
    )

    assert response.status_code == 200
    assert response.get_json() == []


def test_only_latest_vaccine_or_medication_record_can_remind(
    client,
    user_factory,
    pet_factory,
    auth_headers,
    vaccine_factory,
    medication_factory,
):
    user = user_factory()
    pet = pet_factory(user)
    vaccine = vaccine_factory(name="V10")
    medication = medication_factory(name="Vermífugo")
    today = utc_today()

    records = [
        VaccineRecord(
            pet_id=pet.id,
            vaccine_id=vaccine.id,
            administered_date=today - timedelta(days=20),
            next_dose_date=today + timedelta(days=1),
        ),
        VaccineRecord(
            pet_id=pet.id,
            vaccine_id=vaccine.id,
            administered_date=today - timedelta(days=1),
            next_dose_date=None,
        ),
        MedicationRecord(
            pet_id=pet.id,
            medication_id=medication.id,
            dosage="1 dose",
            administration_date=today - timedelta(days=20),
            next_dose_date=today + timedelta(days=2),
        ),
        MedicationRecord(
            pet_id=pet.id,
            medication_id=medication.id,
            dosage="1 dose",
            administration_date=today - timedelta(days=1),
            next_dose_date=None,
        ),
    ]
    db.session.add_all(records)
    db.session.flush()

    response = client.get(
        "/api/appointments/upcoming",
        headers=auth_headers(user),
    )

    assert response.status_code == 200
    assert response.get_json() == []


@pytest.mark.parametrize("days", ["0", "366", "abc", "-1"])
def test_days_out_of_range_or_invalid_returns_422(
    client, user_factory, auth_headers, days
):
    user = user_factory()

    response = client.get(
        f"/api/appointments/upcoming?days={days}",
        headers=auth_headers(user),
    )

    assert response.status_code == 422
    assert set(response.get_json()) == {"error"}
