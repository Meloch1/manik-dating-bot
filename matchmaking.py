from db import search_candidates, record_like, get_mutual_matches, get_incoming_likes, reset_dislikes

def find_candidates(user_id: str, limit: int = 15):
    return search_candidates(user_id, limit)

def like_user(liker_id: str, liked_id: str) -> bool:
    return record_like(liker_id, liked_id, 'like')

def dislike_user(liker_id: str, liked_id: str):
    record_like(liker_id, liked_id, 'dislike')

def get_matches(user_id: str):
    return get_mutual_matches(user_id)

def get_likes(user_id: str):
    return get_incoming_likes(user_id)
