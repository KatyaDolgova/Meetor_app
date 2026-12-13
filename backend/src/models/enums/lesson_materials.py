import enum


class LessonMaterialType(enum.Enum):
    SUMMARY = "summary"
    QA = "qa"


class LessonMaterialStatus(enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    DONE = "DONE"
    FAILED = "FAILED"
