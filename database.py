import json
import logging
import os
from collections.abc import Mapping
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal, InvalidOperation

import mysql.connector
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

EXCEL_FIELDS = (
    ("kw_ih", "KW_IH", "INT"),
    ("asset_status", "ASSET_STATUS", "VARCHAR(255)"),
    ("periode_ps", "PERIODE_PS", "VARCHAR(6)"),
    ("sto", "STO", "VARCHAR(255)"),
    ("telda", "TELDA", "VARCHAR(255)"),
    ("citem", "CITEM", "VARCHAR(255)"),
    ("is_indihome", "IS_INDIHOME", "VARCHAR(255)"),
    ("notel", "NOTEL", "VARCHAR(50)"),
    ("arpu", "ARPU", "DECIMAL(18,2)"),
    ("addon", "ADDON", "TEXT"),
    ("addon_price", "ADDON_PRICE", "DECIMAL(18,2)"),
    ("alamat", "ALAMAT", "TEXT"),
    ("bln_tgk", "BLN_TGK", "INT"),
    ("cek_bayar", "CEK_BAYAR", "VARCHAR(255)"),
    ("cek_hssp_copy", "CEK_HSSP (copy)", "VARCHAR(255)"),
    ("loy_program", "LOY_PROGRAM", "VARCHAR(255)"),
    ("nama", "NAMA", "VARCHAR(255)"),
    ("nama_am", "NAMA_AM", "VARCHAR(255)"),
    ("nd_reference", "ND_REFERENCE", "VARCHAR(255)"),
    ("tot_tgk", "TOT_TGK", "DECIMAL(18,2)"),
    ("trems_rev", "TREMS_REV", "DECIMAL(18,2)"),
    ("trems_rev_ref", "TREMS_REV_REF", "DECIMAL(18,2)"),
    ("unit_copy", "UNIT (copy)", "VARCHAR(255)"),
)
FIELD_COLUMNS = {parameter: column for parameter, column, _ in EXCEL_FIELDS}
INTEGER_COLUMNS = {"KW_IH", "BLN_TGK"}
DECIMAL_COLUMNS = {"ARPU", "ADDON_PRICE", "TOT_TGK", "TREMS_REV", "TREMS_REV_REF"}
EXPECTED_COLUMNS = ("id", *(column for _, column, _ in EXCEL_FIELDS))
EXCEL_IMPORT_MAX_ROWS = 50_000


def get_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )


def _quote_identifier(identifier: str) -> str:
    return f"`{identifier.replace('`', '``')}`"


def _create_table_sql(table_name: str) -> str:
    columns = [
        f"{_quote_identifier(column)} {sql_type} NULL"
        for _, column, sql_type in EXCEL_FIELDS
    ]
    return (
        f"CREATE TABLE {_quote_identifier(table_name)} "
        "(`id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, "
        + ", ".join(columns)
        + ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 "
        "COLLATE=utf8mb4_unicode_ci"
    )


def _table_columns(cursor, table_name: str) -> list[str]:
    cursor.execute(f"SHOW COLUMNS FROM {_quote_identifier(table_name)}")
    return [column[0] for column in cursor.fetchall()]


def _next_table_name(prefix: str, existing_tables: set[str]) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    candidate = f"{prefix}_{timestamp}"
    suffix = 1
    while candidate in existing_tables:
        candidate = f"{prefix}_{timestamp}_{suffix}"
        suffix += 1
    return candidate


def initialize_database() -> None:
    """Create the Excel-shaped table or safely migrate existing table names."""
    conn = get_connection()
    cursor = None
    try:
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES")
        tables = {row[0] for row in cursor.fetchall()}

        excel_table_available = "data_excel" in tables
        if excel_table_available:
            if tuple(_table_columns(cursor, "data_excel")) != EXPECTED_COLUMNS:
                if "pelanggan" not in tables:
                    raise RuntimeError(
                        "Tabel data_excel ditemukan, tetapi kolomnya tidak sesuai "
                        "dengan workbook. Migrasi dibatalkan."
                    )
                excel_table_available = False

        if "pelanggan" not in tables:
            if excel_table_available:
                cursor.execute("RENAME TABLE `data_excel` TO `pelanggan`")
                logger.info("Migrated data_excel to pelanggan without changing rows.")
            else:
                cursor.execute(_create_table_sql("pelanggan"))
                logger.info("Created pelanggan using the Excel column schema.")
        elif tuple(_table_columns(cursor, "pelanggan")) != EXPECTED_COLUMNS:
            backup_table = _next_table_name("pelanggan_backup", tables)
            if excel_table_available:
                cursor.execute(
                    f"RENAME TABLE `pelanggan` TO {_quote_identifier(backup_table)}, "
                    "`data_excel` TO `pelanggan`"
                )
                logger.info(
                    "Preserved the previous pelanggan table as %s and migrated "
                    "data_excel.",
                    backup_table,
                )
            else:
                replacement_table = _next_table_name("pelanggan_new", tables)
                cursor.execute(_create_table_sql(replacement_table))
                cursor.execute(
                    f"RENAME TABLE `pelanggan` TO {_quote_identifier(backup_table)}, "
                    f"{_quote_identifier(replacement_table)} TO `pelanggan`"
                )
                logger.info(
                    "Preserved the previous pelanggan table as %s and created "
                    "the Excel-shaped table.",
                    backup_table,
                )
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS `activity_log` ("
            "`id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, "
            "`telegram_user_id` BIGINT NULL, "
            "`telegram_name` VARCHAR(255) NULL, "
            "`telegram_username` VARCHAR(255) NULL, "
            "`action` VARCHAR(64) NOT NULL, "
            "`target_id` BIGINT NULL, "
            "`outcome` ENUM('started', 'success', 'failed', 'denied') NOT NULL, "
            "`created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, "
            "INDEX `idx_activity_user_created` "
            "(`telegram_user_id`, `created_at`), "
            "INDEX `idx_activity_created` (`created_at`)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 "
            "COLLATE=utf8mb4_unicode_ci"
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()


@contextmanager
def _connection_cursor(dictionary: bool = False):
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=dictionary)
        try:
            yield conn, cursor
        finally:
            cursor.close()
    finally:
        conn.close()


def start_activity(
    telegram_user_id: int | None,
    telegram_name: str | None,
    telegram_username: str | None,
    action: str,
    target_id: int | None = None,
) -> int:
    """Persist an activity attempt before executing its operation."""
    with _connection_cursor() as (conn, cursor):
        cursor.execute(
            "INSERT INTO `activity_log` "
            "(`telegram_user_id`, `telegram_name`, `telegram_username`, "
            "`action`, `target_id`, `outcome`) "
            "VALUES (%s, %s, %s, %s, %s, 'started')",
            (
                telegram_user_id,
                telegram_name,
                telegram_username,
                action,
                target_id,
            ),
        )
        conn.commit()
        return cursor.lastrowid


def complete_activity(
    activity_id: int, outcome: str, target_id: int | None = None
) -> None:
    """Set the outcome for a previously started activity."""
    if outcome not in {"success", "failed"}:
        raise ValueError("Activity outcome must be success or failed.")

    with _connection_cursor() as (conn, cursor):
        cursor.execute(
            "UPDATE `activity_log` "
            "SET `outcome` = %s, `target_id` = COALESCE(%s, `target_id`) "
            "WHERE `id` = %s AND `outcome` = 'started'",
            (outcome, target_id, activity_id),
        )
        if cursor.rowcount != 1:
            raise RuntimeError(
                f"Activity log entry {activity_id} was not in started state."
            )
        conn.commit()


def record_activity(
    telegram_user_id: int | None,
    telegram_name: str | None,
    telegram_username: str | None,
    action: str,
    outcome: str,
    target_id: int | None = None,
) -> None:
    """Persist a completed command or an access-denied activity."""
    if outcome not in {"success", "failed", "denied"}:
        raise ValueError("Activity outcome must be success, failed, or denied.")

    with _connection_cursor() as (conn, cursor):
        cursor.execute(
            "INSERT INTO `activity_log` "
            "(`telegram_user_id`, `telegram_name`, `telegram_username`, "
            "`action`, `target_id`, `outcome`) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (
                telegram_user_id,
                telegram_name,
                telegram_username,
                action,
                target_id,
                outcome,
            ),
        )
        conn.commit()


def get_recent_activity(
    limit: int = 20, *, oldest_first: bool = False
) -> list[dict[str, object]]:
    """Return ordered activity metadata without message or customer values."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("Activity limit must be an integer between 1 and 500.")
    if not isinstance(oldest_first, bool):
        raise ValueError("oldest_first must be a boolean.")

    direction = "ASC" if oldest_first else "DESC"
    with _connection_cursor(dictionary=True) as (_, cursor):
        cursor.execute("SET time_zone = '+00:00'")
        cursor.execute(
            "SELECT `id`, `created_at`, `telegram_user_id`, `telegram_name`, "
            "`telegram_username`, `action`, `target_id`, `outcome` "
            f"FROM `activity_log` ORDER BY `id` {direction} LIMIT %s",
            (limit,),
        )
        return cursor.fetchall()


def get_activity_updates(
    after_id: int,
    pending_ids: set[int],
    limit: int = 500,
) -> list[dict[str, object]]:
    """Return new activities and status updates for in-progress activities."""
    if isinstance(after_id, bool) or not isinstance(after_id, int) or after_id < 0:
        raise ValueError("after_id must be a non-negative integer.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("Activity limit must be an integer between 1 and 500.")
    if any(
        isinstance(activity_id, bool)
        or not isinstance(activity_id, int)
        or activity_id < 1
        for activity_id in pending_ids
    ):
        raise ValueError("pending_ids must contain positive integers.")

    conditions = ["`id` > %s"]
    parameters: list[int] = [after_id]
    if pending_ids:
        ordered_ids = sorted(pending_ids)
        placeholders = ", ".join(["%s"] * len(ordered_ids))
        conditions.append(f"`id` IN ({placeholders})")
        parameters.extend(ordered_ids)

    parameters.append(limit)
    with _connection_cursor(dictionary=True) as (_, cursor):
        cursor.execute("SET time_zone = '+00:00'")
        cursor.execute(
            "SELECT `id`, `created_at`, `telegram_user_id`, `telegram_name`, "
            "`telegram_username`, `action`, `target_id`, `outcome` "
            "FROM `activity_log` "
            f"WHERE ({' OR '.join(conditions)}) "
            "ORDER BY `id` ASC LIMIT %s",
            tuple(parameters),
        )
        return cursor.fetchall()


def _record_fields(
    arguments: Mapping[str, object], *, validate_numeric: bool
) -> dict[str, object]:
    values = {}
    for parameter, column in FIELD_COLUMNS.items():
        value = arguments.get(parameter)
        if value is None:
            continue
        text = str(value).strip()
        if not text:
            continue

        if validate_numeric and column in INTEGER_COLUMNS | DECIMAL_COLUMNS:
            try:
                number = Decimal(text)
            except InvalidOperation as exc:
                raise ValueError(f"{column} harus berisi angka yang valid.") from exc
            if not number.is_finite():
                raise ValueError(f"{column} harus berisi angka yang valid.")
            if column in INTEGER_COLUMNS:
                if number != number.to_integral_value():
                    raise ValueError(f"{column} harus berupa bilangan bulat.")
                values[column] = int(number)
            else:
                try:
                    rounded = number.quantize(Decimal("0.01"))
                except InvalidOperation as exc:
                    raise ValueError(
                        f"{column} melebihi kapasitas angka yang didukung."
                    ) from exc
                if rounded != number:
                    raise ValueError(f"{column} hanya menerima maksimal 2 angka desimal.")
                values[column] = rounded
        else:
            values[column] = text
    return values


def cari_data(
    kw_ih: str = "",
    asset_status: str = "",
    periode_ps: str = "",
    sto: str = "",
    telda: str = "",
    citem: str = "",
    is_indihome: str = "",
    notel: str = "",
    arpu: str = "",
    addon: str = "",
    addon_price: str = "",
    alamat: str = "",
    bln_tgk: str = "",
    cek_bayar: str = "",
    cek_hssp_copy: str = "",
    loy_program: str = "",
    nama: str = "",
    nama_am: str = "",
    nd_reference: str = "",
    tot_tgk: str = "",
    trems_rev: str = "",
    trems_rev_ref: str = "",
    unit_copy: str = "",
) -> str:
    """Cari data dengan filter parsial dari kolom-kolom pada workbook Excel.

    Kosongkan field yang tidak digunakan. `cek_hssp_copy` merujuk ke kolom
    `CEK_HSSP (copy)` dan `unit_copy` merujuk ke `UNIT (copy)`.
    """
    filters = _record_fields(
        {
            "kw_ih": kw_ih,
            "asset_status": asset_status,
            "periode_ps": periode_ps,
            "sto": sto,
            "telda": telda,
            "citem": citem,
            "is_indihome": is_indihome,
            "notel": notel,
            "arpu": arpu,
            "addon": addon,
            "addon_price": addon_price,
            "alamat": alamat,
            "bln_tgk": bln_tgk,
            "cek_bayar": cek_bayar,
            "cek_hssp_copy": cek_hssp_copy,
            "loy_program": loy_program,
            "nama": nama,
            "nama_am": nama_am,
            "nd_reference": nd_reference,
            "tot_tgk": tot_tgk,
            "trems_rev": trems_rev,
            "trems_rev_ref": trems_rev_ref,
            "unit_copy": unit_copy,
        },
        validate_numeric=False,
    )
    query = "SELECT * FROM `pelanggan`"
    params = []
    if filters:
        clauses = [
            f"CAST({_quote_identifier(column)} AS CHAR) LIKE %s"
            for column in filters
        ]
        query += " WHERE " + " AND ".join(clauses)
        params.extend(f"%{value}%" for value in filters.values())
    query += " ORDER BY `id`"

    with _connection_cursor(dictionary=True) as (_, cursor):
        cursor.execute(query, tuple(params))
        results = cursor.fetchall()
    if not results:
        return "Data tidak ditemukan di database."
    return json.dumps(results, ensure_ascii=False, default=str)


def tambah_data(
    kw_ih: str = "",
    asset_status: str = "",
    periode_ps: str = "",
    sto: str = "",
    telda: str = "",
    citem: str = "",
    is_indihome: str = "",
    notel: str = "",
    arpu: str = "",
    addon: str = "",
    addon_price: str = "",
    alamat: str = "",
    bln_tgk: str = "",
    cek_bayar: str = "",
    cek_hssp_copy: str = "",
    loy_program: str = "",
    nama: str = "",
    nama_am: str = "",
    nd_reference: str = "",
    tot_tgk: str = "",
    trems_rev: str = "",
    trems_rev_ref: str = "",
    unit_copy: str = "",
) -> str:
    """Tambah baris dengan kolom Excel yang diketahui; field kosong disimpan NULL."""
    values = _record_fields(
        {
            "kw_ih": kw_ih,
            "asset_status": asset_status,
            "periode_ps": periode_ps,
            "sto": sto,
            "telda": telda,
            "citem": citem,
            "is_indihome": is_indihome,
            "notel": notel,
            "arpu": arpu,
            "addon": addon,
            "addon_price": addon_price,
            "alamat": alamat,
            "bln_tgk": bln_tgk,
            "cek_bayar": cek_bayar,
            "cek_hssp_copy": cek_hssp_copy,
            "loy_program": loy_program,
            "nama": nama,
            "nama_am": nama_am,
            "nd_reference": nd_reference,
            "tot_tgk": tot_tgk,
            "trems_rev": trems_rev,
            "trems_rev_ref": trems_rev_ref,
            "unit_copy": unit_copy,
        },
        validate_numeric=True,
    )
    if not values:
        return "Data tidak ditambahkan karena semua field Excel kosong."

    columns = list(values)
    query = (
        "INSERT INTO `pelanggan` ("
        + ", ".join(_quote_identifier(column) for column in columns)
        + ") VALUES ("
        + ", ".join(["%s"] * len(columns))
        + ")"
    )
    with _connection_cursor() as (conn, cursor):
        cursor.execute(query, tuple(values.values()))
        conn.commit()
        new_id = cursor.lastrowid
    record_name = values.get("NAMA", "-")
    return f"Berhasil menambahkan baris ID {new_id} (NAMA: {record_name})."


def update_data(
    id_pelanggan: int,
    kw_ih: str = "",
    asset_status: str = "",
    periode_ps: str = "",
    sto: str = "",
    telda: str = "",
    citem: str = "",
    is_indihome: str = "",
    notel: str = "",
    arpu: str = "",
    addon: str = "",
    addon_price: str = "",
    alamat: str = "",
    bln_tgk: str = "",
    cek_bayar: str = "",
    cek_hssp_copy: str = "",
    loy_program: str = "",
    nama: str = "",
    nama_am: str = "",
    nd_reference: str = "",
    tot_tgk: str = "",
    trems_rev: str = "",
    trems_rev_ref: str = "",
    unit_copy: str = "",
) -> str:
    """Ubah hanya field Excel yang diisi pada ID baris yang diberikan."""
    values = _record_fields(
        {
            "kw_ih": kw_ih,
            "asset_status": asset_status,
            "periode_ps": periode_ps,
            "sto": sto,
            "telda": telda,
            "citem": citem,
            "is_indihome": is_indihome,
            "notel": notel,
            "arpu": arpu,
            "addon": addon,
            "addon_price": addon_price,
            "alamat": alamat,
            "bln_tgk": bln_tgk,
            "cek_bayar": cek_bayar,
            "cek_hssp_copy": cek_hssp_copy,
            "loy_program": loy_program,
            "nama": nama,
            "nama_am": nama_am,
            "nd_reference": nd_reference,
            "tot_tgk": tot_tgk,
            "trems_rev": trems_rev,
            "trems_rev_ref": trems_rev_ref,
            "unit_copy": unit_copy,
        },
        validate_numeric=True,
    )
    if not values:
        return "Tidak ada data yang diubah karena semua field Excel kosong."

    assignments = ", ".join(
        f"{_quote_identifier(column)} = %s" for column in values
    )
    params = [*values.values(), id_pelanggan]
    with _connection_cursor() as (conn, cursor):
        cursor.execute("SELECT 1 FROM `pelanggan` WHERE `id` = %s", (id_pelanggan,))
        if cursor.fetchone() is None:
            return f"Gagal update: ID {id_pelanggan} tidak ditemukan."
        cursor.execute(
            f"UPDATE `pelanggan` SET {assignments} WHERE `id` = %s",
            tuple(params),
        )
        conn.commit()
    return f"Data ID {id_pelanggan} berhasil diperbarui."


def hapus_data(id_pelanggan: int) -> str:
    """Menghapus satu baris berdasarkan ID; minta konfirmasi sebelum memanggil."""
    with _connection_cursor() as (conn, cursor):
        cursor.execute("DELETE FROM `pelanggan` WHERE `id` = %s", (id_pelanggan,))
        affected = cursor.rowcount
        conn.commit()

    if affected == 0:
        return f"Gagal menghapus: ID {id_pelanggan} tidak ditemukan."
    return f"Baris dengan ID {id_pelanggan} berhasil dihapus permanen."


def export_ke_excel() -> str:
    """Mengekspor seluruh data Excel-shaped di tabel pelanggan ke file .xlsx."""
    file_path = "laporan_pelanggan.xlsx"
    conn = get_connection()
    try:
        df = pd.read_sql("SELECT * FROM `pelanggan` ORDER BY `id`", conn)
        df.to_excel(file_path, index=False)
        return f"Berhasil mengekspor {len(df)} baris data ke file {file_path}."
    finally:
        conn.close()


def import_excel_file(file_path: str) -> dict[str, int]:
    """Insert rows without IDs or with unknown IDs, and update existing IDs."""
    frame = pd.read_excel(file_path, dtype=object, engine="openpyxl")
    if len(frame.index) > EXCEL_IMPORT_MAX_ROWS:
        raise ValueError(
            f"File melebihi batas {EXCEL_IMPORT_MAX_ROWS:,} baris."
        )

    column_names = [column for _, column, _ in EXCEL_FIELDS]
    normalized_columns = {
        column.casefold(): column
        for column in column_names
    }
    headers = [
        str(header).strip().casefold() if header is not None else ""
        for header in frame.columns
    ]
    if len(set(headers)) != len(headers):
        raise ValueError("Header Excel duplikat; setiap kolom harus unik.")

    allowed_headers = set(normalized_columns) | {"id"}
    unknown_headers = [header for header in headers if header not in allowed_headers]
    missing_headers = sorted(set(normalized_columns) - set(headers))
    if unknown_headers or missing_headers:
        details = []
        if missing_headers:
            missing = ", ".join(normalized_columns[name] for name in missing_headers)
            details.append(f"kolom wajib tidak ada: {missing}")
        if unknown_headers:
            unknown = ", ".join(header or "(kosong)" for header in unknown_headers)
            details.append(f"kolom tidak dikenal: {unknown}")
        raise ValueError("Header Excel tidak sesuai; " + "; ".join(details) + ".")

    frame.columns = [
        "id" if header == "id" else normalized_columns[header]
        for header in headers
    ]
    has_id_column = "id" in frame.columns
    import_columns = (["id"] if has_id_column else []) + column_names
    frame = frame[import_columns].astype(object)
    frame = frame.where(pd.notna(frame), None)

    parameter_by_column = {
        column: parameter
        for parameter, column, _ in EXCEL_FIELDS
    }
    validated_rows = []
    seen_ids: set[int] = set()
    for row_index, row in enumerate(frame.to_dict(orient="records"), start=2):
        if has_id_column:
            raw_id = row["id"] if "id" in row else None
            row_id = None
            if raw_id is not None:
                try:
                    id_number = Decimal(str(raw_id).strip())
                    if (
                        not id_number.is_finite()
                        or id_number != id_number.to_integral_value()
                        or id_number <= 0
                    ):
                        raise InvalidOperation
                    row_id = int(id_number)
                except (InvalidOperation, ValueError):
                    raise ValueError(
                        f"ID pada baris Excel {row_index} harus berupa bilangan bulat positif."
                    )
                if row_id in seen_ids:
                    raise ValueError(
                        f"ID {row_id} duplikat pada workbook pada baris {row_index}."
                    )
                seen_ids.add(row_id)
        else:
            row_id = None

        row = {
            column: row[column]
            for column in column_names
        }
        arguments = {
            parameter_by_column[column]: row[column]
            for column in column_names
        }
        values = _record_fields(arguments, validate_numeric=True)
        if row_id is not None or values:
            validated_rows.append((row_id, values))

    if not validated_rows:
        raise ValueError("Tidak ada baris berisi data untuk diimpor.")

    conn = get_connection()
    cursor = None
    try:
        cursor = conn.cursor()

        if has_id_column:
            update_ids = [row_id for row_id, values in validated_rows if row_id is not None]
            existing_ids: set[int] = set()
            if update_ids:
                placeholders = ", ".join(["%s"] * len(update_ids))
                cursor.execute(
                    f"SELECT `id` FROM `pelanggan` WHERE `id` IN ({placeholders})",
                    tuple(update_ids),
                )
                existing_ids = {int(row[0]) for row in cursor.fetchall()}

        updated_rows = 0
        inserted_rows = 0
        insert_columns = list(column_names)
        insert_query = (
            "INSERT INTO `pelanggan` ("
            + ", ".join(_quote_identifier(column) for column in insert_columns)
            + ") VALUES ("
            + ", ".join(["%s"] * len(insert_columns))
            + ")"
        )
        insert_with_id_columns = ["id", *insert_columns]
        insert_with_id_query = (
            "INSERT INTO `pelanggan` ("
            + ", ".join(
                _quote_identifier(column)
                for column in insert_with_id_columns
            )
            + ") VALUES ("
            + ", ".join(["%s"] * len(insert_with_id_columns))
            + ")"
        )

        for row_id, values in validated_rows:
            if row_id is not None:
                if row_id not in existing_ids:
                    cursor.execute(
                        insert_with_id_query,
                        tuple([row_id, *(values.get(column) for column in insert_columns)]),
                    )
                    inserted_rows += 1
                    continue
                if not values:
                    continue
                assignments = ", ".join(
                    f"{_quote_identifier(column)} = %s" for column in values
                )
                cursor.execute(
                    f"UPDATE `pelanggan` SET {assignments} WHERE `id` = %s",
                    tuple([*values.values(), row_id]),
                )
                updated_rows += 1
                continue

            cursor.execute(
                insert_query,
                tuple(values.get(column) for column in insert_columns),
            )
            inserted_rows += 1

        conn.commit()
        return {
            "inserted": inserted_rows,
            "updated": updated_rows,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()
