from datetime import date,datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import CheckConstraint,Date,DateTime,Integer,Numeric,String,func
from sqlalchemy.orm import DeclarativeBase,mapped_column,Mapped

from app.database import engine



class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass


class Expense(Base):

    __tablename__ = "expenses"

    __table_args__  = (CheckConstraint("amount > 0",name = "check_expense_amount_positive"),)

    id : Mapped[int] = mapped_column(Integer, primary_key = True, autoincrement=True)

    description: Mapped[str] = mapped_column(String(150), nullable=False)

    amount : Mapped[Decimal] = mapped_column(Numeric(10,2), nullable = False)

    category: Mapped[str] = mapped_column(String(50), nullable = False)

    expense_date: Mapped[date] = mapped_column(Date, nullable = False)

    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable = True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable = False, server_default=func.now())

    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now(),)

    def __repr__(self) -> str:
        return f"<Expense(id={self.id}, description={self.description!r}, amount={self.amount})>"




def create_table() ->None:

    print("Creating database tables...")

    Base.metadata.create_all(bind=engine)

    print("Tables created successfully!")



if __name__ == "__main__":

    create_table()

    

