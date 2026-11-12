import click
from flask import Flask
from sqlalchemy import select

from .extensions import db
from .models import Breed, Medication, Species, Vaccine

DOG = "Cachorro"
CAT = "Gato"

BREEDS: dict[str, list[str]] = {
    DOG: [
        "Sem raça definida (SRD)",
        "Beagle",
        "Border Collie",
        "Buldogue Francês",
        "Dachshund",
        "Golden Retriever",
        "Labrador Retriever",
        "Lhasa Apso",
        "Maltês",
        "Pastor Alemão",
        "Pinscher",
        "Poodle",
        "Pug",
        "Rottweiler",
        "Shih Tzu",
        "Spitz Alemão",
        "Yorkshire Terrier",
    ],
    CAT: [
        "Sem raça definida (SRD)",
        "Angorá",
        "Bengal",
        "Maine Coon",
        "Persa",
        "Ragdoll",
        "Siamês",
        "Sphynx",
    ],
}

VACCINES: list[tuple[str | None, str]] = [
    (None, "Antirrábica"),
    (DOG, "V8 (polivalente)"),
    (DOG, "V10 (polivalente)"),
    (DOG, "Gripe canina (tosse dos canis)"),
    (DOG, "Giárdia"),
    (DOG, "Leishmaniose"),
    (CAT, "V3 (tríplice felina)"),
    (CAT, "V4 (quádrupla felina)"),
    (CAT, "V5 (quíntupla felina)"),
]

MEDICATIONS: list[tuple[str, str]] = [
    ("Praziquantel + pirantel", "Vermífugo"),
    ("Milbemicina oxima", "Vermífugo"),
    ("Fluralaner", "Antipulgas e carrapatos"),
    ("Afoxolaner", "Antipulgas e carrapatos"),
    ("Selamectina", "Antipulgas e carrapatos"),
    ("Amoxicilina + clavulanato", "Antibiótico"),
    ("Doxiciclina", "Antibiótico"),
    ("Meloxicam", "Anti-inflamatório"),
    ("Prednisolona", "Corticoide"),
    ("Dipirona", "Analgésico"),
    ("Omeprazol", "Protetor gástrico"),
    ("Ondansetrona", "Antiemético"),
]


def seed_catalogs() -> dict[str, int]:
    created = {"species": 0, "breeds": 0, "vaccines": 0, "medications": 0}

    species_by_name: dict[str, Species] = {}
    for name in BREEDS:
        species = db.session.scalar(select(Species).where(Species.name == name))
        if species is None:
            species = Species(name=name)
            db.session.add(species)
            db.session.flush()
            created["species"] += 1
        species_by_name[name] = species

    for species_name, breed_names in BREEDS.items():
        species = species_by_name[species_name]
        existing = set(
            db.session.scalars(
                select(Breed.name).where(Breed.species_id == species.id)
            )
        )
        for breed_name in breed_names:
            if breed_name not in existing:
                db.session.add(Breed(species_id=species.id, name=breed_name))
                created["breeds"] += 1

    for species_name, vaccine_name in VACCINES:
        species_id = species_by_name[species_name].id if species_name else None
        exists = db.session.scalar(
            select(Vaccine.id).where(
                Vaccine.name == vaccine_name,
                Vaccine.species_id.is_(None)
                if species_id is None
                else Vaccine.species_id == species_id,
            )
        )
        if exists is None:
            db.session.add(Vaccine(species_id=species_id, name=vaccine_name))
            created["vaccines"] += 1

    existing_medications = set(db.session.scalars(select(Medication.name)))
    for name, category in MEDICATIONS:
        if name not in existing_medications:
            db.session.add(Medication(name=name, category=category))
            created["medications"] += 1

    db.session.commit()
    return created


@click.command("seed")
def seed_command() -> None:
    created = seed_catalogs()
    summary = ", ".join(f"{table}: {count}" for table, count in created.items())
    click.echo(f"Seed concluído. Registros criados -> {summary}")


def register_cli(app: Flask) -> None:
    app.cli.add_command(seed_command)
