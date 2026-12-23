import os
import uuid
import logging
from typing import Optional, List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Form, UploadFile, File, Request, status
from sqlalchemy.orm import Session

from src.config import settings
from src.database import get_db
from src.models.user import User
from src.models.interview import Interview, Question, InterviewStatus
from src.schemas.interview import (
    InterviewCreate,
    InterviewCreateResponse,
    InterviewDetail,
    StartInterviewResponse,
    CurrentQuestionResponse,
    SubmitAnswerResponse,
    InterviewListResponse,
    InterviewListItem,
    QuestionOut,
    SpeechMetricsSchema,
    EvaluationSchema,
    HintRequest,
    HintResponse,
    IdealAnswerRequest,
    IdealAnswerResponse,
    FollowUpRequest,
    FollowUpResponse
)
from src.schemas.report import ReportResponse, ReportData
from src.services.visitor_service import get_visitor
from src.services.ai_service import get_ai_provider
from src.services.speech_provider import get_speech_provider
from src.services.evaluation_service import process_and_evaluate_answer
from src.services.report_service import generate_interview_report
from src.services.speech_service import calculate_speech_metrics
from src.middleware.error_handler import APIException

logger = logging.getLogger("synterview")

ALLOWED_AUDIO_EXTENSIONS = {".webm", ".wav", ".mp3", ".m4a", ".mp4", ".ogg", ".oga", ".flac"}

def _parse_duration(value) -> float:
    try:
        return max(0.0, min(float(value), 3600.0))
    except (TypeError, ValueError):
        return 0.0


router = APIRouter(prefix="/api/interviews", tags=["Interviews"])


def _average_scores(interview: Interview) -> Optional[dict]:
    evaluations = [a.evaluation for a in interview.answers if a.evaluation]
    if not evaluations:
        return None
    return {
        name: round(sum(getattr(e, f"{name}_score") for e in evaluations) / len(evaluations))
        for name in ("technical", "relevance", "clarity", "communication")
    }


@router.post("", response_model=InterviewCreateResponse, status_code=status.HTTP_201_CREATED)
def create_interview(
    data: InterviewCreate,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = Interview(
        user_id=current_user.id,
        role=data.role,
        experience=data.experience,
        difficulty=data.difficulty,
        interview_type=data.interviewType,
        number_of_questions=data.numberOfQuestions,
        status=InterviewStatus.CREATED,
        current_question_index=0
    )
    db.add(interview)
    db.commit()
    db.refresh(interview)

    return InterviewCreateResponse(
        success=True,
        interview=InterviewDetail(
            id=interview.id,
            role=interview.role,
            experience=interview.experience,
            difficulty=interview.difficulty,
            interviewType=interview.interview_type,
            numberOfQuestions=interview.number_of_questions,
            status=interview.status,
            currentQuestionIndex=interview.current_question_index,
            createdAt=interview.created_at
        )
    )


@router.post("/{interview_id}/start", response_model=StartInterviewResponse)
async def start_interview(
    interview_id: str,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = db.query(Interview).filter(
        Interview.id == interview_id,
        Interview.user_id == current_user.id
    ).first()

    if not interview:
        raise APIException(status.HTTP_404_NOT_FOUND, "INTERVIEW_NOT_FOUND", "Interview not found")

    if interview.status == InterviewStatus.COMPLETED:
        raise APIException(status.HTTP_400_BAD_REQUEST, "INTERVIEW_COMPLETED", "Interview is already completed")

    # Generate questions if not already generated
    if not interview.questions:
        # What this visitor was asked before, oldest first, so a new interview brings new questions
        asked_before = [
            text for (text,) in db.query(Question.text)
            .join(Interview, Question.interview_id == Interview.id)
            .filter(Interview.user_id == current_user.id)
            .order_by(Interview.created_at, Question.order)
            .all()
        ]

        ai_provider = get_ai_provider()
        generated_qs = await ai_provider.generate_questions(
            role=interview.role,
            experience=interview.experience,
            difficulty=interview.difficulty,
            interview_type=interview.interview_type,
            count=interview.number_of_questions,
            previous_questions=asked_before[-50:]
        )

        generated_qs = (generated_qs or [])[:interview.number_of_questions]

        for idx, q_data in enumerate(generated_qs, start=1):
            question = Question(
                interview_id=interview.id,
                text=q_data.get("text", f"Question {idx}"),
                category=q_data.get("category", "General"),
                difficulty=q_data.get("difficulty", interview.difficulty),
                order=idx
            )
            db.add(question)

        db.commit()

    # Starting an interview that is already under way resumes it instead of wiping progress
    if interview.status != InterviewStatus.IN_PROGRESS:
        interview.status = InterviewStatus.IN_PROGRESS
        interview.started_at = datetime.now(timezone.utc)
        interview.current_question_index = 0
        db.commit()
    db.refresh(interview)

    ordered = sorted(interview.questions, key=lambda q: q.order)
    index = min(interview.current_question_index, len(ordered) - 1)
    first_question = ordered[index]

    return StartInterviewResponse(
        success=True,
        interviewId=interview.id,
        questionNumber=index + 1,
        totalQuestions=len(interview.questions),
        question=QuestionOut(
            id=first_question.id,
            text=first_question.text,
            category=first_question.category,
            difficulty=first_question.difficulty
        )
    )


@router.get("/{interview_id}/current", response_model=CurrentQuestionResponse)
def get_current_question(
    interview_id: str,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = db.query(Interview).filter(
        Interview.id == interview_id,
        Interview.user_id == current_user.id
    ).first()

    if not interview:
        raise APIException(status.HTTP_404_NOT_FOUND, "INTERVIEW_NOT_FOUND", "Interview not found")

    if not interview.questions:
        raise APIException(status.HTTP_400_BAD_REQUEST, "INTERVIEW_NOT_STARTED", "Interview questions have not been generated yet")

    sorted_qs = sorted(interview.questions, key=lambda q: q.order)
    current_idx = interview.current_question_index

    if current_idx >= len(sorted_qs):
        raise APIException(status.HTTP_400_BAD_REQUEST, "INTERVIEW_ALREADY_COMPLETED", "Interview is already completed")

    current_q = sorted_qs[current_idx]

    return CurrentQuestionResponse(
        success=True,
        questionNumber=current_idx + 1,
        totalQuestions=len(sorted_qs),
        question=QuestionOut(
            id=current_q.id,
            text=current_q.text,
            category=current_q.category,
            difficulty=current_q.difficulty
        )
    )


@router.post("/{interview_id}/answer", response_model=SubmitAnswerResponse)
async def submit_answer(
    interview_id: str,
    request: Request,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = db.query(Interview).filter(
        Interview.id == interview_id,
        Interview.user_id == current_user.id
    ).first()

    if not interview:
        raise APIException(status.HTTP_404_NOT_FOUND, "INTERVIEW_NOT_FOUND", "Interview not found")

    if interview.status == InterviewStatus.COMPLETED:
        raise APIException(status.HTTP_400_BAD_REQUEST, "INTERVIEW_COMPLETED", "Interview is already completed")

    sorted_qs = sorted(interview.questions, key=lambda q: q.order)
    if interview.current_question_index >= len(sorted_qs):
        raise APIException(status.HTTP_400_BAD_REQUEST, "NO_MORE_QUESTIONS", "All questions have been answered")

    current_q = sorted_qs[interview.current_question_index]

    question_id = None
    answer_text = None
    transcript_text = None
    duration_seconds = 0.0
    client_duration = 0.0
    recordings = []
    follow_up = None

    content_type = request.headers.get("content-type", "")

    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        question_id = form.get("questionId")
        answer_text = form.get("answer")
        follow_up = (form.get("followUp") or "").strip()[:500] or None
        # One clip for the answer, and another when a follow-up question was asked
        audio_files = [f for f in form.getlist("audio") if f]
        client_duration = _parse_duration(form.get("durationSeconds"))

        transcripts = []
        total_bytes = 0
        for audio_file in audio_files[:3]:
            content = await audio_file.read()
            total_bytes += len(content)
            if total_bytes > settings.MAX_UPLOAD_MB * 1024 * 1024:
                raise APIException(
                    status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    "AUDIO_TOO_LARGE",
                    f"Audio exceeds the {settings.MAX_UPLOAD_MB} MB limit"
                )

            # Never use the client-supplied filename for the path; keep only a safe extension
            ext = os.path.splitext(os.path.basename(audio_file.filename or ""))[1].lower()
            if ext not in ALLOWED_AUDIO_EXTENSIONS:
                ext = ".webm"
            temp_path = os.path.join(settings.UPLOAD_DIR, f"{uuid.uuid4()}{ext}")

            with open(temp_path, "wb") as f:
                f.write(content)

            logger.info(f"[AUDIO] Received audio upload ({len(content)} bytes)")

            # Process with STT Provider
            try:
                stt_result = await get_speech_provider().transcribe_audio(temp_path)
                transcripts.append(stt_result.get("transcript", ""))
                duration_seconds += stt_result.get("duration_seconds", 0.0)
                recordings.append(stt_result.get("words", []))
                logger.info(f"[STT] Extracted {len(transcripts[-1])} chars")
            finally:
                # Always clean up temporary audio file after processing
                if os.path.exists(temp_path):
                    try:
                        os.unlink(temp_path)
                    except Exception as e:
                        logger.warning(f"Could not remove temp audio file {temp_path}: {e}")

        # If any clip could not be transcribed, the browser's transcript of the whole answer is more complete
        if transcripts and all(t.strip() for t in transcripts):
            transcript_text = " ".join(transcripts)
        elif not (answer_text or "").strip():
            transcript_text = " ".join(t for t in transcripts if t.strip())
    else:
        # Process JSON text answer
        try:
            body = await request.json()
            question_id = body.get("questionId")
            answer_text = body.get("answer")
            client_duration = _parse_duration(body.get("durationSeconds"))
            follow_up = str(body.get("followUp") or "").strip()[:500] or None
        except Exception:
            raise APIException(status.HTTP_400_BAD_REQUEST, "INVALID_REQUEST_BODY", "Invalid JSON request body")

    # Server-side STT may be unavailable; fall back to the duration measured by the client
    if not duration_seconds and client_duration:
        duration_seconds = client_duration

    if not (answer_text or "").strip() and not (transcript_text or "").strip():
        raise APIException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "NO_SPEECH_DETECTED",
            "Could not detect speech in the recording."
        )

    # Process & evaluate answer
    eval_result = await process_and_evaluate_answer(
        db=db,
        interview=interview,
        question=current_q,
        answer_text=answer_text,
        transcript=transcript_text,
        duration_seconds=duration_seconds,
        recordings=recordings,
        follow_up=follow_up
    )

    next_question_out = None
    if eval_result.get("nextQuestion"):
        nq = eval_result["nextQuestion"]
        next_question_out = QuestionOut(
            id=nq.id,
            text=nq.text,
            category=nq.category,
            difficulty=nq.difficulty
        )

    return SubmitAnswerResponse(
        success=True,
        completed=eval_result["completed"],
        evaluation=EvaluationSchema(**eval_result["evaluation"]),
        speechMetrics=SpeechMetricsSchema(**eval_result["speechMetrics"]),
        nextQuestion=next_question_out,
        transcript=eval_result.get("transcript"),
        message="Interview completed" if eval_result["completed"] else None
    )


@router.get("/{interview_id}/report", response_model=ReportResponse)
def get_interview_report(
    interview_id: str,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = db.query(Interview).filter(
        Interview.id == interview_id,
        Interview.user_id == current_user.id
    ).first()

    if not interview:
        raise APIException(status.HTTP_404_NOT_FOUND, "INTERVIEW_NOT_FOUND", "Interview not found")

    report_data = generate_interview_report(db, interview)
    return ReportResponse(
        success=True,
        report=ReportData(**report_data)
    )


@router.get("", response_model=InterviewListResponse)
def list_interviews(
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interviews = (
        db.query(Interview)
        .filter(Interview.user_id == current_user.id)
        .order_by(Interview.created_at.desc())
        .all()
    )

    items = [
        InterviewListItem(
            id=i.id,
            role=i.role,
            interviewType=i.interview_type,
            scores=_average_scores(i) if i.status == InterviewStatus.COMPLETED else None,
            status=i.status,
            createdAt=i.created_at
        )
        for i in interviews
    ]

    return InterviewListResponse(success=True, interviews=items)


@router.get("/{interview_id}", response_model=InterviewCreateResponse)
def get_interview_detail(
    interview_id: str,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = db.query(Interview).filter(
        Interview.id == interview_id,
        Interview.user_id == current_user.id
    ).first()

    if not interview:
        raise APIException(status.HTTP_404_NOT_FOUND, "INTERVIEW_NOT_FOUND", "Interview not found")

    return InterviewCreateResponse(
        success=True,
        interview=InterviewDetail(
            id=interview.id,
            role=interview.role,
            experience=interview.experience,
            difficulty=interview.difficulty,
            interviewType=interview.interview_type,
            numberOfQuestions=interview.number_of_questions,
            status=interview.status,
            currentQuestionIndex=interview.current_question_index,
            createdAt=interview.created_at
        )
    )


@router.delete("/{interview_id}")
def delete_interview(
    interview_id: str,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = db.query(Interview).filter(
        Interview.id == interview_id,
        Interview.user_id == current_user.id
    ).first()

    if not interview:
        raise APIException(status.HTTP_404_NOT_FOUND, "INTERVIEW_NOT_FOUND", "Interview not found")

    db.delete(interview)
    db.commit()

    return {"success": True, "message": "Interview deleted successfully"}


@router.post("/{interview_id}/follow-up", response_model=FollowUpResponse)
async def get_follow_up(
    interview_id: str,
    payload: FollowUpRequest,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = db.query(Interview).filter(
        Interview.id == interview_id,
        Interview.user_id == current_user.id
    ).first()
    if not interview:
        raise APIException(status.HTTP_404_NOT_FOUND, "INTERVIEW_NOT_FOUND", "Interview not found")

    question = next((q for q in interview.questions if q.id == payload.questionId), None)
    if not question:
        raise APIException(status.HTTP_404_NOT_FOUND, "QUESTION_NOT_FOUND", "Question not found")

    metrics = calculate_speech_metrics(payload.answer)
    state = {
        "role": interview.role,
        "experience": interview.experience,
        "question": question.text,
        "targetTopic": question.category,
        "answer": payload.answer,
        "previousQuestions": [q.text for q in interview.questions if q.order < question.order],
        "speechFeatures": {"words": metrics["total_words"], "fillerWords": metrics["filler_words"]},
    }
    return FollowUpResponse(success=True, followUp=await get_ai_provider().generate_follow_up(state))


@router.post("/{interview_id}/hint", response_model=HintResponse)
async def get_question_hint(
    interview_id: str,
    payload: HintRequest,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = db.query(Interview).filter(
        Interview.id == interview_id,
        Interview.user_id == current_user.id
    ).first()
    if not interview:
        raise APIException(status.HTTP_404_NOT_FOUND, "INTERVIEW_NOT_FOUND", "Interview not found")

    question = db.query(Question).filter(
        Question.id == payload.question_id,
        Question.interview_id == interview.id
    ).first()

    # Fallback to current question if ID not found directly
    if not question:
        questions = sorted(interview.questions, key=lambda q: q.order)
        if interview.current_question_index < len(questions):
            question = questions[interview.current_question_index]
        else:
            question = questions[0] if questions else None

    question_text = question.text if question else "Explain how you approach complex software engineering challenges."

    ai_provider = get_ai_provider()
    res = await ai_provider.generate_hint(
        question=question_text,
        hint_level=payload.hint_level,
        role=interview.role,
        experience=interview.experience,
        difficulty=interview.difficulty,
        interview_type=interview.interview_type
    )

    return HintResponse(
        success=True,
        hint=res.get("hint", "Focus on defining core requirements first."),
        hint_level=res.get("hint_level", payload.hint_level),
        total_hints=res.get("total_hints", 5)
    )


@router.post("/{interview_id}/ideal-answer", response_model=IdealAnswerResponse)
async def get_question_ideal_answer(
    interview_id: str,
    payload: IdealAnswerRequest,
    current_user: User = Depends(get_visitor),
    db: Session = Depends(get_db)
):
    interview = db.query(Interview).filter(
        Interview.id == interview_id,
        Interview.user_id == current_user.id
    ).first()
    if not interview:
        raise APIException(status.HTTP_404_NOT_FOUND, "INTERVIEW_NOT_FOUND", "Interview not found")

    question = db.query(Question).filter(
        Question.id == payload.question_id,
        Question.interview_id == interview.id
    ).first()

    if not question:
        questions = sorted(interview.questions, key=lambda q: q.order)
        if interview.current_question_index < len(questions):
            question = questions[interview.current_question_index]
        else:
            question = questions[0] if questions else None

    question_text = question.text if question else "Explain how you approach complex software engineering challenges."

    ai_provider = get_ai_provider()
    res = await ai_provider.generate_ideal_answer(
        question=question_text,
        role=interview.role,
        experience=interview.experience,
        difficulty=interview.difficulty,
        interview_type=interview.interview_type
    )

    return IdealAnswerResponse(
        success=True,
        ideal_answer=res.get("ideal_answer", "A strong answer starts with clear problem definition and architectural principles.")
    )

