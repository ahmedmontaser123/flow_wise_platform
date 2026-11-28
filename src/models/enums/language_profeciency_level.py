from enum import Enum

class CandidateStatus(str,Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    FLUENT = "fluent"
    NATIVE = "nateive"
    MOTHERTOUNGE = "mother toungue"