from pathlib import Path

import cloudinary
import cloudinary.uploader
from werkzeug.utils import secure_filename

import config.secrets as secrets

_PLACEHOLDER_PREFIX = "replace-with-"
_UPLOAD_ROOT = Path(__file__).resolve().parent.parent / "static" / "uploads"


def _has_cloudinary_config():
    values = (secrets.CLOUD_NAME, secrets.API_KEY, secrets.API_SECRET)
    return all(
        v and not v.startswith(_PLACEHOLDER_PREFIX) and v.lower() != "local"
        for v in values
    )


# Cloudinary configuration
if _has_cloudinary_config():
    cloudinary.config(
        cloud_name=secrets.CLOUD_NAME,
        api_key=secrets.API_KEY,
        api_secret=secrets.API_SECRET,
        secure=True
    )


def _save_local(file, file_name, foldername):
    """Store uploaded images under static/uploads when Cloudinary is not configured."""
    safe_folder = secure_filename(foldername) or "misc"
    ext = Path(getattr(file, "filename", "") or "").suffix or ".png"
    safe_name = f"{secure_filename(file_name) or 'upload'}{ext}"
    target_dir = _UPLOAD_ROOT / safe_folder
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / safe_name
    if hasattr(file, "save"):
        file.save(str(target_path))
    else:
        with open(target_path, "wb") as out:
            out.write(file.read())
    return {"secure_url": f"/static/uploads/{safe_folder}/{safe_name}"}


def upload(file, file_name, foldername):
    if not _has_cloudinary_config():
        try:
            return _save_local(file, file_name, foldername)
        except Exception as e:
            print(f"Error/local_upload: {e}")
            return False

    try:
        result = cloudinary.uploader.upload(
            file=file, public_id=file_name,
            folder=foldername, unique_filename=False
        )
        # unique_filename: False --> use original filename without adding
        # random chars for uniqueness

        return result
    except Exception as e:
        print(f"Error/upload: {e}")
        return False
