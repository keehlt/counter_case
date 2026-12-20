from pydantic import BaseModel, Field


class StartGameRequest(BaseModel):
    player_name: str = Field(default="Player", min_length=1, max_length=60)


class PitchRequest(BaseModel):
    pitch: str = Field(min_length=20, max_length=5000)


class ReplyRequest(BaseModel):
    reply: str = Field(min_length=2, max_length=3000)


class EvidenceRequest(BaseModel):
    claim_id: str = Field(min_length=1, max_length=40)
    source_link: str = Field(min_length=3, max_length=500)
    source_type: str = Field(min_length=2, max_length=60)
    sample_size: str = Field(min_length=1, max_length=60)
    evidence_date: str = Field(min_length=4, max_length=40)
    finding: str = Field(min_length=10, max_length=500)


class ChallengeRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=2000)


class BluffCallRequest(BaseModel):
    note: str = Field(default="", max_length=500)
