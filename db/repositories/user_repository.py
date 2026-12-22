from datetime import datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from db.database import SessionLocal
from db.models.user import UserModel


class EmailAlreadyRegistered(Exception):
    pass


class UserRepository:

    @staticmethod
    def normalise_email(email: str) -> str:
        return email.strip().lower()

    @classmethod
    def create(
        cls,
        email: str,
        password_hash: str,
        display_name: str,
    ) -> UserModel:

        user = UserModel(
            id=str(uuid4()),
            email=cls.normalise_email(email),
            password_hash=password_hash,
            display_name=display_name.strip(),
            profile_debate_count=0,
            created_at=datetime.now(),
        )

        with SessionLocal() as session:

            session.add(user)

            try:
                session.commit()
            except IntegrityError as error:
                # Unique email; also covers two registrations racing.
                session.rollback()
                raise EmailAlreadyRegistered(user.email) from error

            session.refresh(user)
            session.expunge(user)

            return user

    @classmethod
    def get_by_email(cls, email: str) -> UserModel | None:

        with SessionLocal() as session:

            user = session.scalar(
                select(UserModel).where(
                    UserModel.email == cls.normalise_email(email)
                )
            )

            if user is not None:
                session.expunge(user)

            return user

    @staticmethod
    def get_by_id(user_id: str) -> UserModel | None:

        with SessionLocal() as session:

            user = session.get(UserModel, user_id)

            if user is not None:
                session.expunge(user)

            return user

    @staticmethod
    def save_profile(
        user_id: str,
        profile_json: str,
        debate_count: int,
    ) -> None:

        with SessionLocal() as session:

            user = session.get(UserModel, user_id)

            if user is None:
                return

            user.profile_json = profile_json
            user.profile_debate_count = debate_count

            session.commit()
