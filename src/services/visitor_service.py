import hashlib
import re
from typing import Optional

from fastapi import Depends, Header, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.database import get_db
from src.models.user import User
from src.middleware.error_handler import APIException

# A random ID each browser makes for itself and sends with every request
CLIENT_ID = re.compile(r"[A-Za-z0-9-]{16,64}")


def get_visitor(x_client_id: Optional[str] = Header(None), db: Session = Depends(get_db)) -> User:
    """There are no accounts: this keeps one browser's interviews apart from another's."""
    if not x_client_id or not CLIENT_ID.fullmatch(x_client_id):
        raise APIException(status.HTTP_400_BAD_REQUEST, "CLIENT_ID_REQUIRED", "X-Client-Id header is missing or invalid")

    # Hashed, so the database never holds the value that gives access, and no old account can be claimed
    visitor_id = "guest-" + hashlib.sha256(x_client_id.encode("utf-8")).hexdigest()[:32]
    visitor = db.query(User).filter(User.id == visitor_id).first()
    if visitor:
        return visitor

    visitor = User(id=visitor_id, name="Guest", email=f"{visitor_id}@guest.local", password_hash="")
    db.add(visitor)
    try:
        db.commit()
    except IntegrityError:
        # Another request from the same browser created it first
        db.rollback()
        return db.query(User).filter(User.id == visitor_id).one()
    return visitor
