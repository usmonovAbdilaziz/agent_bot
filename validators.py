"""Input validation and sanitization."""
import re
from typing import Optional, Dict, Any
from dataclasses import dataclass


class ValidationError(Exception):
    """Validation error exception."""

    def __init__(self, field: str, message: str):
        self.field = field
        self.message = message
        super().__init__(f"{field}: {message}")


@dataclass
class InviteCreateRequest:
    """Invite creation request validation."""
    title: str
    description: str
    media_kind: str
    file_id: str
    design: str
    type: str
    details: Dict[str, Any]

    @classmethod
    def validate(cls, data: Dict[str, Any]) -> "InviteCreateRequest":
        """Validate invite creation request."""
        title = data.get("title", "").strip()
        if not 1 <= len(title) <= 120:
            raise ValidationError("title", "Sarlavha 1–120 belgidan iborat bo'lishi kerak.")

        description = data.get("description", "").strip()
        if not 1 <= len(description) <= 2000:
            raise ValidationError("description", "Tavsif 1–2000 belgidan iborat bo'lishi kerak.")

        media_kind = data.get("media_kind", "none")
        if media_kind not in ("none", "photo", "video"):
            raise ValidationError("media_kind", "Media turi noto'g'ri.")

        file_id = data.get("file_id", "")
        if media_kind != "none" and not file_id:
            raise ValidationError("file_id", "Media file_id kerak.")

        design = data.get("design", "classic")
        if not re.match(r'^[a-z_]+$', design):
            raise ValidationError("design", "Dizayn nomi noto'g'ri.")

        invite_type = data.get("type", "fun")
        if invite_type not in ("fun", "ceremony", "love_gift", "meeting"):
            raise ValidationError("type", "Taklif turi noto'g'ri.")

        details = data.get("details", {})
        if not isinstance(details, dict):
            raise ValidationError("details", "Details ob'ekt bo'lishi kerak.")

        return cls(
            title=title,
            description=description,
            media_kind=media_kind,
            file_id=file_id,
            design=design,
            type=invite_type,
            details=details
        )


@dataclass
class AcceptRequest:
    """Accept request validation."""
    no_attempts: int
    meeting_response: Optional[Dict[str, Any]]

    @classmethod
    def validate(cls, data: Dict[str, Any]) -> "AcceptRequest":
        """Validate accept request."""
        if not isinstance(data, dict):
            raise ValidationError("body", "Javob formati noto'g'ri.")
        no_attempts = data.get("no_attempts", 0)
        if isinstance(no_attempts, bool) or not isinstance(no_attempts, int) or not 0 <= no_attempts <= 1000000:
            raise ValidationError("no_attempts", "Urinishlar soni noto'g'ri.")

        meeting_response = data.get("meeting_response")
        if meeting_response is not None and not isinstance(meeting_response, dict):
            raise ValidationError("meeting_response", "Meeting response ob'ekt bo'lishi kerak.")

        return cls(
            no_attempts=no_attempts,
            meeting_response=meeting_response
        )


@dataclass
class UnlockGiftRequest:
    """Unlock gift request validation."""
    code: str

    @classmethod
    def validate(cls, data: Dict[str, Any]) -> "UnlockGiftRequest":
        """Validate unlock gift request."""
        code = data.get("code", "")
        if not isinstance(code, str) or len(code) != 4 or not code.isdigit():
            raise ValidationError("code", "4 xonali kodni kiriting.")

        return cls(code=code)


def sanitize_string(value: str, max_length: Optional[int] = None) -> str:
    """Sanitize string input."""
    if not isinstance(value, str):
        return ""

    # Remove HTML tags
    value = re.sub(r'<[^>]+>', '', value)

    # Remove special characters (keep basic punctuation)
    value = re.sub(r"[^\w\s\-.,!?;:]", '', value)

    # Trim whitespace
    value = value.strip()

    # Truncate if needed
    if max_length and len(value) > max_length:
        value = value[:max_length]

    return value


def validate_phone_number(phone: str) -> Optional[str]:
    """Validate phone number."""
    if not isinstance(phone, str):
        return None

    # Remove all non-digit characters
    digits = re.sub(r'\D', '', phone)

    # Check length (8-15 digits)
    if 8 <= len(digits) <= 15:
        return digits

    return None


def validate_user_id(user_id: Any) -> Optional[int]:
    """Validate user ID."""
    try:
        uid = int(user_id)
        if uid > 0:
            return uid
    except (ValueError, TypeError):
        pass
    return None


def validate_invite_id(invite_id: Any) -> Optional[int]:
    """Validate invite ID."""
    try:
        iid = int(invite_id)
        if iid > 0:
            return iid
    except (ValueError, TypeError):
        pass
    return None


def validate_token(token: str) -> bool:
    """Validate token format."""
    if not isinstance(token) or not isinstance(token, str):
        return False
    # Token should be alphanumeric and reasonable length
    return bool(re.match(r'^[a-zA-Z0-9_-]{8,64}$', token))


class RequestValidator:
    """Centralized request validator."""

    @staticmethod
    def validate_invite_create(data: Dict[str, Any]) -> InviteCreateRequest:
        """Validate invite creation request."""
        return InviteCreateRequest.validate(data)

    @staticmethod
    def validate_accept(data: Dict[str, Any]) -> AcceptRequest:
        """Validate accept request."""
        return AcceptRequest.validate(data)

    @staticmethod
    def validate_unlock_gift(data: Dict[str, Any]) -> UnlockGiftRequest:
        """Validate unlock gift request."""
        return UnlockGiftRequest.validate(data)

    @staticmethod
    def sanitize_input(data: Dict[str, Any], fields: list) -> Dict[str, Any]:
        """Sanitize input fields."""
        sanitized = {}
        for field in fields:
            if field in data:
                value = data[field]
                if isinstance(value, str):
                    sanitized[field] = sanitize_string(value)
                else:
                    sanitized[field] = value
        return sanitized
