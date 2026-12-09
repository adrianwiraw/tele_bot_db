import os
import mysql.connector
import pandas as pd
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )


def cari_data(nama: str, alamat: str, keterangan: str) -> str:
    """Mencari data pelanggan berdasarkan filter nama, alamat, atau keterangan. Kirim string kosong '' jika filter tidak dipakai."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    query = "SELECT * FROM pelanggan WHERE 1=1"
    params = []

    if nama and nama.strip():
        query += " AND nama LIKE %s"
        params.append(f"%{nama.strip()}%")
    if alamat and alamat.strip():
        query += " AND alamat LIKE %s"
        params.append(f"%{alamat.strip()}%")
    if keterangan and keterangan.strip():
        query += " AND keterangan LIKE %s"
        params.append(f"%{keterangan.strip()}%")

    cursor.execute(query, tuple(params))
    results = cursor.fetchall()
    cursor.close()
    conn.close()

    if not results:
        return "Data tidak ditemukan di database."
    return str(results)


def tambah_data(nama: str, alamat: str, no_hp: str, keterangan: str) -> str:
    """Menambahkan data pelanggan baru ke database. Kirim '-' untuk no_hp atau 'Aktif' untuk keterangan jika tidak disebut."""
    final_hp = no_hp.strip() if no_hp and no_hp.strip() else "-"
    final_ket = keterangan.strip() if keterangan and keterangan.strip() else "Aktif"

    conn = get_connection()
    cursor = conn.cursor()

    query = "INSERT INTO pelanggan (nama, alamat, no_hp, keterangan) VALUES (%s, %s, %s, %s)"
    cursor.execute(query, (nama.strip(), alamat.strip(), final_hp, final_ket))
    conn.commit()
    new_id = cursor.lastrowid

    cursor.close()
    conn.close()
    return f"Berhasil menambahkan data baru dengan ID: {new_id} (Nama: {nama}, Alamat: {alamat})."


def update_data(
    id_pelanggan: int, nama: str, alamat: str, no_hp: str, keterangan: str
) -> str:
    """Mengubah data pelanggan berdasarkan ID pelanggan. Kirim string kosong '' untuk field yang tidak ingin diubah."""
    conn = get_connection()
    cursor = conn.cursor()

    updates = []
    params = []

    if nama and nama.strip():
        updates.append("nama = %s")
        params.append(nama.strip())
    if alamat and alamat.strip():
        updates.append("alamat = %s")
        params.append(alamat.strip())
    if no_hp and no_hp.strip():
        updates.append("no_hp = %s")
        params.append(no_hp.strip())
    if keterangan and keterangan.strip():
        updates.append("keterangan = %s")
        params.append(keterangan.strip())

    if not updates:
        cursor.close()
        conn.close()
        return "Tidak ada data yang diubah karena semua field kosong."

    params.append(id_pelanggan)
    query = f"UPDATE pelanggan SET {', '.join(updates)} WHERE id = %s"

    cursor.execute(query, tuple(params))
    conn.commit()
    affected = cursor.rowcount

    cursor.close()
    conn.close()

    if affected == 0:
        return f"Gagal update: ID {id_pelanggan} tidak ditemukan."
    return f"Data ID {id_pelanggan} berhasil diperbarui."


def hapus_data(id_pelanggan: int) -> str:
    """Menghapus data pelanggan berdasarkan ID pelanggan."""
    conn = get_connection()
    cursor = conn.cursor()

    query = "DELETE FROM pelanggan WHERE id = %s"
    cursor.execute(query, (id_pelanggan,))
    conn.commit()
    affected = cursor.rowcount

    cursor.close()
    conn.close()

    if affected == 0:
        return f"Gagal menghapus: ID {id_pelanggan} tidak ditemukan."
    return f"Data dengan ID {id_pelanggan} berhasil dihapus permanen."


def export_ke_excel() -> str:
    """Mengekspor seluruh data pelanggan dari MySQL ke file Excel (.xlsx)."""
    file_path = "laporan_pelanggan.xlsx"
    conn = get_connection()
    try:
        df = pd.read_sql("SELECT * FROM pelanggan", conn)
        df.to_excel(file_path, index=False)
        return f"Berhasil mengekspor {len(df)} baris data ke file {file_path}."
    finally:
        conn.close()
