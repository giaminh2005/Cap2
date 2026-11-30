"""
backend/database.py  (MODULE M2 - Nen tang backend, phu trach: Minh)
----------------------------------------------------------------------
Ket noi CSDL dung chung cho moi router. Tach ra tu api_server.py cu.

- Mac dinh dung SQLite: file backend/smartcau.db (tu tao khi chay lan dau,
  KHONG dua len GitHub - da co trong .gitignore).
- Muon doi sang PostgreSQL/MySQL: chi can set bien moi truong
  SMARTCAU_DATABASE_URL, code cac router giu nguyen (loi ich cua ORM).
"""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()  # doc file .env o thu muc goc du an (neu co)

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_DB = f"sqlite:///{os.path.join(_THIS_DIR, 'smartcau.db')}"
DATABASE_URL = os.environ.get("SMARTCAU_DATABASE_URL", _DEFAULT_DB)

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    # CSDL online (Supabase): giu san ket noi de khoi mo lai (moi lan mo mat vai tram ms),
    # thay ket noi cu truoc khi may chu Supabase tu cat, giu ket noi song bang TCP keepalive.
    _pg_args = {"connect_timeout": 10, "keepalives": 1, "keepalives_idle": 30, "keepalives_interval": 10,
                "keepalives_count": 3} if DATABASE_URL.startswith(("postgresql", "postgres")) else {}
    engine = create_engine(DATABASE_URL, connect_args=_pg_args, pool_size=10, max_overflow=20,
                           pool_recycle=300, pool_pre_ping=os.environ.get("SMARTCAU_DB_PRE_PING") == "1")
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def get_db():
    """Dependency cua FastAPI: mo 1 phien lam viec CSDL cho moi request va
    TU DONG dong lai sau khi xong (ke ca khi loi). Dung trong router:

        def my_endpoint(db: Session = Depends(get_db)): ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_schema(bind=None):
    """Tao bang con thieu VA bo sung cot moi vao bang da co (SQLite khong tu
    lam viec nay khi nang cap code) -> file smartcau.db cu van chay duoc."""
    from sqlalchemy import inspect, text

    bind = bind or engine
    Base.metadata.create_all(bind=bind)
    insp = inspect(bind)
    with bind.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in existing:
                    continue
                coltype = col.type.compile(dialect=bind.dialect)
                conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {coltype}'))
    # Chi muc moi them vao code (create_all khong tao cho bang DA CO) -> tao bo sung, bang lon chi mat vai giay
    insp = inspect(bind)
    for table in Base.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        have = {i["name"] for i in insp.get_indexes(table.name)}
        for idx in table.indexes:
            if idx.name and idx.name not in have:
                try:
                    idx.create(bind=bind, checkfirst=True)
                except Exception as e:   # khong tao duoc chi muc thi van chay binh thuong, chi cham hon
                    print(f"[database] Không tạo được chỉ mục {idx.name}: {e}")
