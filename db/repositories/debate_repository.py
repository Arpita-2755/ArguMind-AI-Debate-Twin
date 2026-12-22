from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select, update

from app.debate_status import DebateStatus
from db.database import SessionLocal
from db.models.debate import DebateModel


class DebateRepository:

    @staticmethod
    def create(
        user_id: str,
        topic: str,
        user_stance: str,
        ai_stance: str,
        total_rounds: int,
        state_json: dict,
        debate_id: str | None = None,
    ) -> DebateModel:

        now = datetime.now()

        debate = DebateModel(
            id=debate_id or str(uuid4()),
            user_id=user_id,
            topic=topic,
            user_stance=user_stance,
            ai_stance=ai_stance,
            status=DebateStatus.PREPARING.value,
            stage="Queued",
            current_round=1,
            total_rounds=total_rounds,
            state_json=state_json,
            created_at=now,
            updated_at=now,
        )

        with SessionLocal() as session:
            session.add(debate)
            session.commit()
            session.refresh(debate)
            session.expunge(debate)

        return debate

    @staticmethod
    def get(debate_id: str) -> DebateModel | None:

        with SessionLocal() as session:

            debate = session.get(DebateModel, debate_id)

            if debate is not None:
                session.expunge(debate)

            return debate

    @classmethod
    def get_for_user(cls, debate_id: str, user_id: str) -> DebateModel | None:
        """None if missing or owned by someone else (both look like 404)."""

        debate = cls.get(debate_id)

        if debate is None or debate.user_id != user_id:
            return None

        return debate

    @staticmethod
    def list_for_user(
        user_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[DebateModel], int]:

        with SessionLocal() as session:

            total = session.scalar(
                select(func.count()).select_from(DebateModel).where(
                    DebateModel.user_id == user_id
                )
            )

            debates = session.scalars(
                select(DebateModel)
                .where(DebateModel.user_id == user_id)
                .order_by(DebateModel.created_at.desc())
                .limit(limit)
                .offset(offset)
            ).all()

            for debate in debates:
                session.expunge(debate)

            return list(debates), total

    @staticmethod
    def count_created_since(user_id: str, since: timedelta) -> int:

        with SessionLocal() as session:

            return session.scalar(
                select(func.count()).select_from(DebateModel).where(
                    DebateModel.user_id == user_id,
                    DebateModel.created_at >= datetime.now() - since,
                )
            )

    @staticmethod
    def claim(
        debate_id: str,
        from_statuses: set[DebateStatus],
        to_status: DebateStatus,
        stage: str,
    ) -> bool:
        """
        Atomically move a debate into a running status. Only one caller
        can win, so a double-clicked "send" starts one job, not two.
        """

        with SessionLocal() as session:

            result = session.execute(
                update(DebateModel)
                .where(
                    DebateModel.id == debate_id,
                    DebateModel.status.in_([s.value for s in from_statuses]),
                )
                .values(
                    status=to_status.value,
                    stage=stage,
                    error=None,
                    updated_at=datetime.now(),
                )
            )

            session.commit()

            return result.rowcount == 1

    @staticmethod
    def set_stage(debate_id: str, stage: str) -> None:

        with SessionLocal() as session:

            session.execute(
                update(DebateModel)
                .where(DebateModel.id == debate_id)
                .values(stage=stage, updated_at=datetime.now())
            )

            session.commit()

    @staticmethod
    def save(
        debate_id: str,
        status: DebateStatus,
        state_json: dict | None = None,
        current_round: int | None = None,
        total_rounds: int | None = None,
        winner: str | None = None,
        error: str | None = None,
    ) -> None:
        """End of a job: new status, optional new state; stage cleared."""

        values = {
            "status": status.value,
            "stage": None,
            "error": error,
            "updated_at": datetime.now(),
        }

        if state_json is not None:
            values["state_json"] = state_json
        if current_round is not None:
            values["current_round"] = current_round
        if total_rounds is not None:
            values["total_rounds"] = total_rounds
        if winner is not None:
            values["winner"] = winner

        with SessionLocal() as session:

            session.execute(
                update(DebateModel)
                .where(DebateModel.id == debate_id)
                .values(**values)
            )

            session.commit()

    @staticmethod
    def delete(debate_id: str) -> None:

        with SessionLocal() as session:

            debate = session.get(DebateModel, debate_id)

            if debate is not None:
                session.delete(debate)
                session.commit()

    @staticmethod
    def recover_interrupted() -> int:
        """
        Run at start-up: jobs that were running when the server stopped
        will never finish. Put each debate where the user can carry on.
        """

        message = "The server restarted while this was running. Please try again."

        moves = (
            (DebateStatus.PREPARING, DebateStatus.FAILED),
            (DebateStatus.PROCESSING_TURN, DebateStatus.AWAITING_ARGUMENT),
            (DebateStatus.FINISHING, DebateStatus.FINISH_FAILED),
        )

        recovered = 0

        with SessionLocal() as session:

            for from_status, to_status in moves:

                result = session.execute(
                    update(DebateModel)
                    .where(DebateModel.status == from_status.value)
                    .values(
                        status=to_status.value,
                        stage=None,
                        error=message,
                        updated_at=datetime.now(),
                    )
                )

                recovered += result.rowcount

            session.commit()

        return recovered
