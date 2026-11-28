from datetime import date
from pathlib import Path

from sqlalchemy import inspect, select

from app import create_app
from app.db.models import (
    AvailabilityBlock,
    AvailabilityTimeSlot,
    Category,
    Instructor,
    InstructorVehicle,
    LessonStatus,
    LessonType,
    Vehicle,
)
from app.extensions import db

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "exports"
OUTPUT_FILE = OUTPUT_DIR / "registros_fijos.txt"


def consultar_tabla(modelo, filtros=(), orden=()):
    """Consulta una tabla y devuelve todas sus columnas y registros."""
    columnas = [columna.key for columna in inspect(modelo).mapper.column_attrs]
    consulta = select(modelo)

    for filtro in filtros:
        consulta = consulta.where(filtro)

    if orden:
        consulta = consulta.order_by(*orden)

    filas = db.session.scalars(consulta).all()

    registros = []
    for fila in filas:
        registro = {}

        for nombre_columna in columnas:
            valor = getattr(fila, nombre_columna)

            if hasattr(valor, "isoformat"):
                valor = valor.isoformat()

            registro[nombre_columna] = valor

        registros.append(registro)

    return {
        "columnas": columnas,
        "registros": registros,
    }


def consultar_datos_fijos():
    """Consulta los catálogos y relaciones fijas usados en agendamiento."""
    app = create_app()

    with app.app_context():
        return {
            "fecha_extraccion": date.today().isoformat(),
            "instructors": consultar_tabla(
                Instructor,
                orden=[Instructor.id],
            ),
            "vehicles": consultar_tabla(
                Vehicle,
                orden=[Vehicle.id],
            ),
            "instructor_vehicles": consultar_tabla(
                InstructorVehicle,
                orden=[
                    InstructorVehicle.instructor_id,
                    InstructorVehicle.vehicle_id,
                    InstructorVehicle.id,
                ],
            ),
            "categories": consultar_tabla(
                Category,
                orden=[Category.id],
            ),
            "lesson_statuses": consultar_tabla(
                LessonStatus,
                orden=[LessonStatus.id],
            ),
            "lesson_types": consultar_tabla(
                LessonType,
                orden=[LessonType.id],
            ),
            "availability_blocks": consultar_tabla(
                AvailabilityBlock,
                orden=[
                    AvailabilityBlock.weekday,
                    AvailabilityBlock.time_slot_id,
                    AvailabilityBlock.id,
                ],
            ),
            "availability_time_slots": consultar_tabla(
                AvailabilityTimeSlot,
                orden=[
                    AvailabilityTimeSlot.start_time,
                    AvailabilityTimeSlot.id,
                ],
            ),
        }


def exportar_a_txt(datos):
    """Exporta las tablas consultadas a exports/registros-fijos.txt."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    lineas = [
        "REGISTROS FIJOS PARA AGENDAMIENTO",
        f"Fecha de extracción: {datos['fecha_extraccion']}",
        "",
    ]

    for nombre_tabla, contenido in datos.items():
        if nombre_tabla == "fecha_extraccion":
            continue

        lineas.extend(
            [
                f"=== Tabla: {nombre_tabla} ===",
                "Columnas:",
                ", ".join(contenido["columnas"]),
                "Registros:",
            ]
        )

        for registro in contenido["registros"]:
            campos = [
                f"{columna}={registro[columna]!r}" for columna in contenido["columnas"]
            ]
            lineas.append(" | ".join(campos))

        lineas.append("")

    OUTPUT_FILE.write_text("\n".join(lineas), encoding="utf-8")
    return OUTPUT_FILE


if __name__ == "__main__":
    datos = consultar_datos_fijos()
    archivo = exportar_a_txt(datos)

    print("TXT de registros fijos creado")
