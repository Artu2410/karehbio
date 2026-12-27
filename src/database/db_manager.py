"""SQLite persistence for patients and biomechanical evaluations."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


def validar_dni(dni: Any) -> str:
    """El DNI también da nombre a una carpeta: solo letras, números, puntos y guiones."""
    limpio = str(dni or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9](?:[.-]?[A-Za-z0-9]){0,19}", limpio):
        raise ValueError("El DNI solo puede tener letras, números, puntos y guiones")
    return limpio


class DatabaseManager:
    def __init__(self, db_path: str | Path = "data/karehbio.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def init_db(self) -> None:
        with self.get_connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS pacientes (
                    dni TEXT PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    apellido TEXT NOT NULL,
                    obra_social TEXT,
                    edad INTEGER,
                    fecha_nacimiento TEXT,
                    sexo TEXT,
                    fecha_registro TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS evaluaciones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dni_paciente TEXT NOT NULL,
                    fecha TEXT NOT NULL,
                    zona TEXT NOT NULL,
                    segmento TEXT NOT NULL,
                    mediciones_json TEXT NOT NULL,
                    landmarks_json TEXT NOT NULL,
                    image_path TEXT,
                    video_path TEXT,
                    FOREIGN KEY (dni_paciente) REFERENCES pacientes(dni)
                );
                """
            )
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(pacientes)").fetchall()
            }
            if "fecha_nacimiento" not in columns:
                connection.execute("ALTER TABLE pacientes ADD COLUMN fecha_nacimiento TEXT")
            evaluation_columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(evaluaciones)").fetchall()
            }
            if "image_path" not in evaluation_columns:
                connection.execute("ALTER TABLE evaluaciones ADD COLUMN image_path TEXT")
            if "video_path" not in evaluation_columns:
                connection.execute("ALTER TABLE evaluaciones ADD COLUMN video_path TEXT")

    def buscar_paciente_por_dni(self, dni: str) -> dict[str, Any] | None:
        with self.get_connection() as connection:
            row = connection.execute(
                "SELECT dni, nombre, apellido, obra_social, edad, fecha_nacimiento, sexo, fecha_registro "
                "FROM pacientes WHERE dni = ?",
                (dni.strip(),),
            ).fetchone()
        return dict(row) if row else None

    def guardar_o_actualizar_paciente(self, paciente: dict[str, Any]) -> None:
        required = ("dni", "nombre", "apellido")
        if any(not str(paciente.get(field, "")).strip() for field in required):
            raise ValueError("DNI, nombre y apellido son obligatorios")
        dni = validar_dni(paciente["dni"])
        with self.get_connection() as connection:
            connection.execute(
                """
                INSERT INTO pacientes
                    (dni, nombre, apellido, obra_social, edad, fecha_nacimiento, sexo, fecha_registro)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(dni) DO UPDATE SET
                    nombre = excluded.nombre,
                    apellido = excluded.apellido,
                    obra_social = excluded.obra_social,
                    edad = excluded.edad,
                    fecha_nacimiento = excluded.fecha_nacimiento,
                    sexo = excluded.sexo
                """,
                (
                    dni,
                    str(paciente["nombre"]).strip(),
                    str(paciente["apellido"]).strip(),
                    paciente.get("obra_social", ""),
                    paciente.get("edad"),
                    paciente.get("fecha_nacimiento"),
                    paciente.get("sexo", ""),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )

    def guardar_evaluacion(
        self,
        dni: str,
        zona: str,
        segmento: str,
        mediciones: dict[str, Any],
        landmarks_3d: list | dict,
        image_path: str | None = None,
        video_path: str | None = None,
    ) -> int:
        with self.get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO evaluaciones
                    (dni_paciente, fecha, zona, segmento, mediciones_json, landmarks_json, image_path, video_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dni.strip(),
                    datetime.now().isoformat(timespec="seconds"),
                    zona,
                    segmento,
                    json.dumps(mediciones, ensure_ascii=True),
                    json.dumps(landmarks_3d, ensure_ascii=True),
                    image_path,
                    video_path,
                ),
            )
            return int(cursor.lastrowid)

    def obtener_evaluaciones_paciente(
        self, dni: str, segmento: str | None = None
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM evaluaciones WHERE dni_paciente = ?"
        parameters: list[Any] = [dni.strip()]
        if segmento:
            query += " AND segmento = ?"
            parameters.append(segmento)
        query += " ORDER BY fecha ASC"
        with self.get_connection() as connection:
            rows = connection.execute(query, parameters).fetchall()
        evaluations = []
        for row in rows:
            item = dict(row)
            item["mediciones"] = json.loads(item.pop("mediciones_json"))
            item["landmarks_3d"] = json.loads(item.pop("landmarks_json"))
            evaluations.append(item)
        return evaluations
