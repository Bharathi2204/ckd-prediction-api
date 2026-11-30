# from models import (
#     Patient,
#     Admin,
#     PredictionRecord,
#     AdminLoginLog,
#     ActivityLog
# )

# print("SQLAlchemy models imported successfully!")

# print("\nRegistered tables:")
# for table in Patient.metadata.sorted_tables:
#     print(table.name)


from sqlalchemy import inspect
from database import engine

inspector = inspect(engine)

print("MySQL tables detected by SQLAlchemy:")

for table_name in inspector.get_table_names():
    print(table_name)