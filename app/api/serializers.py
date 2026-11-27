from ..utils.time import to_iso


def person_dict(person, storage) -> dict:
    try:
        image_url = storage.presign(person.image_key)
    except Exception:
        image_url = None
    return {
        "id": person.id,
        "name": person.name,
        "student_no": person.student_no,
        "dept": person.dept,
        "image_url": image_url,
        "created_at": to_iso(person.created_at),
    }
