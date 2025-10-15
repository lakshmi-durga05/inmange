from typing import Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ims.common.db import SessionLocal, User
from ims.common.security import hash_password, check_password, create_jwt


class AuthService:
    def __init__(self, session: Optional[Session] = None):
        self._external_session = session

    def _get_session(self) -> Session:
        return self._external_session or SessionLocal()

    def ensure_default_admin(self):
        s = self._get_session()
        close = self._external_session is None
        try:
            if not s.query(User).filter_by(username="admin").first():
                user = User(username="admin", password_hash=hash_password("admin123"), role="Admin")
                s.add(user)
                s.commit()
        finally:
            if close:
                s.close()

    def create_user(self, username: str, password: str, role: str = "Viewer") -> Tuple[bool, str]:
        s = self._get_session()
        close = self._external_session is None
        try:
            user = User(username=username, password_hash=hash_password(password), role=role)
            s.add(user)
            s.commit()
            return True, "User created"
        except IntegrityError:
            s.rollback()
            return False, "Username already exists"
        finally:
            if close:
                s.close()

    def authenticate(self, username: str, password: str) -> Tuple[bool, Optional[User], Optional[str], str]:
        s = self._get_session()
        close = self._external_session is None
        try:
            user = s.query(User).filter_by(username=username).first()
            if user and check_password(password, user.password_hash):
                token = create_jwt({"sub": user.username, "role": user.role, "uid": user.id})
                return True, user, token, "Authenticated"
            return False, None, None, "Invalid credentials"
        finally:
            if close:
                s.close()

    @staticmethod
    def has_role(user: User, allowed: list[str]) -> bool:
        return user.role in allowed
