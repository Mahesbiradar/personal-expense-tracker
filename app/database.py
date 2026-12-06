from app.config import DATABASE_URL

from sqlalchemy import create_engine, text

from sqlalchemy.exc import SQLAlchemyError

engine = create_engine(DATABASE_URL)

def test_connection():

    try:

        with engine.connect() as connection:

            result = connection.execute(text("SELECT 1"))

            # value = result.scalar()

            print("Database connection successful!")
            print(f"Query result: {result}")

    except SQLAlchemyError as e:
        # 6. Handle connection failures explicitly without silently ignoring them
        print("Database connection failed!")
        print(f"Error details: {e}")
        raise


if __name__ == "__main__":
    print("The database file is loading")

    test_connection()