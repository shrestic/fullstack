from sqlalchemy.orm import declarative_base, declared_attr


class CustomBase:
    """Base class for all database models"""

    # Generate __tablename__ automatically based on class name
    @declared_attr.directive
    def __tablename__(cls) -> str:
        # declared_attr calls this with the class, which pyright cannot see
        return cls.__name__.lower()  # pyright: ignore[reportAttributeAccessIssue]


# Create the base class for all models
Base = declarative_base(cls=CustomBase)
