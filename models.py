import dataclasses
from typing import Optional

@dataclasses.dataclass
class UserProfile:
    telegram_id: str
    username: Optional[str] = None
    name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None  # 'м' or 'ж'
    target_gender: Optional[str] = None  # 'м', 'ж', 'все'
    bio: Optional[str] = None
    interests: Optional[str] = None
    location: Optional[str] = None
    photo_url: Optional[str] = None
    photo_file_id: Optional[str] = None
    is_vip: int = 0  # 1 if VIP
    superlikes_count: int = 0

@dataclasses.dataclass
class LikeRecord:
    liker_id: str
    liked_id: str
    status: str  # 'like', 'dislike', 'superlike'
