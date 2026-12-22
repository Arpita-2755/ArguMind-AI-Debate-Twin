from enum import Enum


class DebateStatus(str, Enum):
    """
    PREPARING ---------> AWAITING_ARGUMENT <------------+
       |  (memory, plan)      |  POST /turns             | turn failed:
       v                      v                          | back, with error
     FAILED            PROCESSING_TURN -----------------+
                              |  last round, or POST /finish
                              v
                          FINISHING ----> FINISH_FAILED (POST /finish retries)
                              |
                              v
                          COMPLETED
    """

    PREPARING = "preparing"
    AWAITING_ARGUMENT = "awaiting_argument"
    PROCESSING_TURN = "processing_turn"
    FINISHING = "finishing"
    COMPLETED = "completed"
    FINISH_FAILED = "finish_failed"
    FAILED = "failed"


# A background job is working on the debate.
RUNNING_STATUSES = {
    DebateStatus.PREPARING,
    DebateStatus.PROCESSING_TURN,
    DebateStatus.FINISHING,
}
