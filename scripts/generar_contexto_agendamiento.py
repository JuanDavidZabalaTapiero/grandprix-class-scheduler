from datetime import date
from pathlib import Path

from sqlalchemy import inspect, select

from app import create_app
from app.db.models import (
    BlockedDay,
    Enrollment,
    InstructorBlockedSlot,
    Lesson,
    Student,
    StudentAvailability,
    StudentNote,
    StudentPreference,
)
from app.extensions import db

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "exports"
OUTPUT_FILE = OUTPUT_DIR / "contexto_agendamiento.txt"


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


def consultar_matriculas_pendientes():
    return consultar_tabla(
        Enrollment,
        filtros=[Enrollment.schedule_completed.is_(False)],
        orden=[Enrollment.created_at, Enrollment.id],
    )


def consultar_alumnos(ids_alumnos):
    return consultar_tabla(
        Student,
        filtros=[Student.id.in_(ids_alumnos)],
        orden=[Student.created_at, Student.id],
    )


def consultar_notas_alumnos(ids_alumnos):
    return consultar_tabla(
        StudentNote,
        filtros=[StudentNote.student_id.in_(ids_alumnos)],
        orden=[StudentNote.created_at, StudentNote.id],
    )


def consultar_disponibilidad_alumnos(ids_alumnos):
    return consultar_tabla(
        StudentAvailability,
        filtros=[StudentAvailability.student_id.in_(ids_alumnos)],
        orden=[
            StudentAvailability.student_id,
            StudentAvailability.availability_block_id,
        ],
    )


def consultar_preferencias_alumnos(ids_alumnos):
    return consultar_tabla(
        StudentPreference,
        filtros=[StudentPreference.student_id.in_(ids_alumnos)],
        orden=[StudentPreference.student_id],
    )


def consultar_bloqueos_instructores(fecha_actual):
    return consultar_tabla(
        InstructorBlockedSlot,
        filtros=[InstructorBlockedSlot.date > fecha_actual],
        orden=[
            InstructorBlockedSlot.date,
            InstructorBlockedSlot.start_time,
            InstructorBlockedSlot.instructor_id,
        ],
    )


def consultar_dias_bloqueados(fecha_actual):
    return consultar_tabla(
        BlockedDay,
        filtros=[BlockedDay.date > fecha_actual],
        orden=[BlockedDay.date, BlockedDay.instructor_id],
    )


def consultar_clases_futuras(fecha_actual):
    return consultar_tabla(
        Lesson,
        filtros=[Lesson.date >= fecha_actual],
        orden=[
            Lesson.date,
            Lesson.start_time,
            Lesson.instructor_vehicle_id,
            Lesson.id,
        ],
    )


def consultar_historial_clases_matriculas(ids_matriculas, fecha_actual):
    return consultar_tabla(
        Lesson,
        filtros=[
            Lesson.enrollment_id.in_(ids_matriculas),
            Lesson.date < fecha_actual,
        ],
        orden=[
            Lesson.enrollment_id,
            Lesson.date,
            Lesson.start_time,
            Lesson.id,
        ],
    )


def consultar_datos_dependientes():
    """Consulta las tablas dependientes en orden y conecta sus registros por IDs."""
    app = create_app()

    fecha_actual = date.today()

    with app.app_context():
        matriculas = consultar_matriculas_pendientes()

        ids_alumnos = sorted(
            {registro["student_id"] for registro in matriculas["registros"]}
        )
        ids_matriculas = sorted(
            {registro["id"] for registro in matriculas["registros"]}
        )

        return {
            "fecha_extraccion": fecha_actual.isoformat(),
            "enrollments": matriculas,
            "students": consultar_alumnos(ids_alumnos),
            "student_notes": consultar_notas_alumnos(ids_alumnos),
            "student_availabilities": consultar_disponibilidad_alumnos(ids_alumnos),
            "student_preferences": consultar_preferencias_alumnos(ids_alumnos),
            "instructor_blocked_slots": consultar_bloqueos_instructores(fecha_actual),
            "blocked_days": consultar_dias_bloqueados(fecha_actual),
            "lessons": consultar_clases_futuras(fecha_actual),
            "lesson_history": consultar_historial_clases_matriculas(
                ids_matriculas,
                fecha_actual,
            ),
        }


def exportar_a_txt(datos):
    """Exporta las columnas y registros consultados a exports/."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    lineas = [
        "CONTEXTO DE AGENDAMIENTO",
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
    datos = consultar_datos_dependientes()
    archivo = exportar_a_txt(datos)

    print(f"TXT creado: {archivo}")
    print(
        "Matrículas pendientes:",
        len(datos["enrollments"]["registros"]),
    )
