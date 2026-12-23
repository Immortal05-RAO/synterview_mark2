from typing import Dict, Optional, List
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class InterviewCreate(BaseModel):
    role: str = Field(..., json_schema_extra={"example": "Software Engineer"})
    experience: str = Field("Fresher", json_schema_extra={"example": "Fresher"})
    difficulty: str = Field("Medium", json_schema_extra={"example": "Medium"})
    interviewType: str = Field("Technical", json_schema_extra={"example": "Technical"})
    numberOfQuestions: int = Field(5, ge=1, le=10)


class QuestionOut(BaseModel):
    id: str
    text: str
    category: Optional[str] = "Technical"
    difficulty: Optional[str] = "Medium"

    model_config = ConfigDict(from_attributes=True)


class InterviewDetail(BaseModel):
    id: str
    role: str
    experience: str
    difficulty: str
    interviewType: str
    numberOfQuestions: int
    status: str
    currentQuestionIndex: Optional[int] = 0
    createdAt: datetime

    model_config = ConfigDict(from_attributes=True)


class InterviewCreateResponse(BaseModel):
    success: bool = True
    interview: InterviewDetail


class StartInterviewResponse(BaseModel):
    success: bool = True
    interviewId: str
    questionNumber: int
    totalQuestions: int
    question: QuestionOut


class CurrentQuestionResponse(BaseModel):
    success: bool = True
    questionNumber: int
    totalQuestions: int
    question: QuestionOut


class SpeechMetricsSchema(BaseModel):
    totalWords: int = 0
    durationSeconds: float = 0.0
    wordsPerMinute: float = 0.0
    fillerWords: int = 0
    fillerRate: float = 0.0
    repeatedWords: int = 0
    pauseCount: int = 0
    longPauseCount: int = 0
    averagePauseSeconds: float = 0.0
    longestPauseSeconds: float = 0.0


class LexicalSchema(BaseModel):
    words: int = 0
    sentences: int = 0
    coveredTerms: List[str] = []
    missedTerms: List[str] = []
    structureCues: List[str] = []


class EvaluationSchema(BaseModel):
    """Kept as separate observations on purpose: there is no overall score."""
    technicalScore: int = 0
    relevanceScore: int = 0
    clarityScore: int = 0
    communicationScore: int = 0
    relevance: str = ""
    missingConcepts: List[str] = []
    clarityObservations: List[str] = []
    feedback: str = ""
    strengths: List[str] = []
    improvements: List[str] = []
    source: str = ""  # "ai" or "rules"; empty for answers from before this was recorded
    lexical: Optional[LexicalSchema] = None
    semanticSimilarity: Optional[float] = None


class SubmitAnswerResponse(BaseModel):
    success: bool = True
    completed: bool = False
    evaluation: EvaluationSchema
    speechMetrics: Optional[SpeechMetricsSchema] = None
    nextQuestion: Optional[QuestionOut] = None
    transcript: Optional[str] = None
    message: Optional[str] = None


class InterviewListItem(BaseModel):
    id: str
    role: str
    interviewType: str
    scores: Optional[Dict[str, int]] = None  # averages per dimension, completed interviews only
    status: str
    createdAt: datetime


class InterviewListResponse(BaseModel):
    success: bool = True
    interviews: List[InterviewListItem]


class FollowUpRequest(BaseModel):
    questionId: str
    answer: str = Field(..., min_length=1, max_length=5000)


class FollowUpResponse(BaseModel):
    success: bool = True
    followUp: str


class HintRequest(BaseModel):
    question_id: str
    hint_level: int = Field(1, ge=1, le=5)


class HintResponse(BaseModel):
    success: bool = True
    hint: str
    hint_level: int
    total_hints: int = 5


class IdealAnswerRequest(BaseModel):
    question_id: str


class IdealAnswerResponse(BaseModel):
    success: bool = True
    ideal_answer: str

