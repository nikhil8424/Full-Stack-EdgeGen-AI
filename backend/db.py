from datetime import datetime, timezone
from sqlalchemy import create_engine, ForeignKey, Integer, String, Text, JSON, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker
from .config import DATABASE_URL


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    domain: Mapped[str] = mapped_column(String(40))
    created: Mapped[datetime] = mapped_column(DateTime, default=now)
    artifacts: Mapped[list["Artifact"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Artifact(Base):
    """Versioned project records, including schemas, datasets, cases and runs."""
    __tablename__ = "artifacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    data: Mapped[dict] = mapped_column(JSON)
    created: Mapped[datetime] = mapped_column(DateTime, default=now)
    project: Mapped[Project] = relationship(back_populates="artifacts")


engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
Session = sessionmaker(engine, expire_on_commit=False)


def save(db, project_id, kind, data):
    row = Artifact(project_id=project_id, kind=kind, data=data)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def latest(db, project_id, kind):
    return db.query(Artifact).filter_by(project_id=project_id, kind=kind).order_by(Artifact.id.desc()).first()
