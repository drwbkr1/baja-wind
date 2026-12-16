"""Verify an unmodified 2026 INEGI road archive and open a private read-only copy."""
from contextlib import contextmanager
from hashlib import file_digest, sha256
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import zipfile

from collect import require

ROOT = Path(__file__).resolve().parents[1]/"data"/"roads"/"rnc2026"
ARCHIVE = "794551207567_gpk.zip"
MEMBER = "conjunto_de_datos/rnc2026.gpkg"
NBYTES = 1181270541
ZIP_SHA = "73cf13075da0d5cfe28c5d342d26db52609b64ed1e8109089c386f4e1f71b831"
GPKG_SHA = "85048d0e0b3251d819c0b360224579d7615eb7a3ebc80e1d821fc56c29d40a94"
CREDIT = "Fuente: INEGI, Red Nacional de Caminos 2026"
URL = ("https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/"
       "bvinegi/productos/geografia/caminos/2026/"+ARCHIVE)


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def prepare(folder=ROOT):
    """Never execute or unpack arbitrary ZIP members. Keep the full archive intact."""
    archive = folder/ARCHIVE
    require(archive.stat().st_size==NBYTES and digest(archive)==ZIP_SHA,"Different national archive")
    path = folder/Path(MEMBER).name
    if path.exists():
        require(digest(path)==GPKG_SHA,"Different GeoPackage")
        return path
    with TemporaryDirectory(dir=folder) as tmp, zipfile.ZipFile(archive) as z:
        require(len(z.namelist())==len(set(z.namelist()))<100 and
                sum(i.file_size for i in z.infolist())<10_000_000_000,"Unexpected archive")
        require(MEMBER in z.namelist(),"Missing road data")
        target = Path(tmp)/path.name
        h = sha256()
        for m in z.infolist():
            if m.is_dir():
                continue
            # Reading to the end checks the CRC for every member, including metadata.
            with z.open(m) as src:
                if m.filename==MEMBER:
                    with target.open("xb") as out:
                        for chunk in iter(lambda:src.read(2**20),b""):
                            h.update(chunk)
                            out.write(chunk)
                else:
                    while src.read(2**20):
                        pass
        require(h.hexdigest()==GPKG_SHA,"Unexpected road package hash")
        target.rename(path)
    return path


@contextmanager
def connect(path):
    conn = sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE,True)
        conn.execute("PRAGMA query_only=ON")
        require(conn.execute("PRAGMA application_id").fetchone()==(0x47504B47,),"Not a GeoPackage")
        require(conn.execute("SELECT column_name,geometry_type_name,srs_id FROM gpkg_geometry_columns "
                             "WHERE table_name='red_vial'").fetchall()==[("geom","LINESTRING",6365)],
                "Unexpected road type or reference system")
        yield conn
    finally:
        conn.close()
