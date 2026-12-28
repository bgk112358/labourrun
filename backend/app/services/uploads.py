from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings
from app.core.exceptions import AppError

MAX_COVER_BYTES = 5 * 1024 * 1024
COVER_SIZE = (1200, 800)
SHARE_COVER_SIZE = (500, 400)
ACTIVITY_IMAGE_MAX_SIDE = 1600
AVATAR_SIZE = (512, 512)
AVATAR_RATIO = 1.0
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def _center_crop(image: Image.Image, target_ratio: float) -> Image.Image:
    width, height = image.size
    ratio = width / height
    if abs(ratio - target_ratio) < 0.001:
        return image
    if ratio > target_ratio:
        new_width = int(height * target_ratio)
        left = (width - new_width) // 2
        return image.crop((left, 0, left + new_width, height))
    new_height = int(width / target_ratio)
    top = (height - new_height) // 2
    return image.crop((0, top, width, top + new_height))


def _to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    return image.convert("RGB")


def _limit_max_side(image: Image.Image, max_side: int) -> Image.Image:
    width, height = image.size
    long_side = max(width, height)
    if long_side <= max_side:
        return image
    scale = max_side / long_side
    new_size = (
        max(1, int(round(width * scale))),
        max(1, int(round(height * scale))),
    )
    return image.resize(new_size, Image.Resampling.LANCZOS)


def resolve_upload_path(url: str | None) -> Path | None:
    if not url or not url.startswith("/uploads/"):
        return None
    relative = url[len("/uploads/"):].split("?", 1)[0].lstrip("/")
    if not relative:
        return None
    root = Path(settings.upload_dir).resolve()
    target = (root / relative).resolve()
    if target != root and root not in target.parents:
        return None
    if not target.is_file():
        return None
    return target


def render_share_cover(path: Path) -> bytes:
    """把封面图完整拉伸为 5:4，用于微信分享卡片，不裁剪图片内容。"""
    try:
        with Image.open(path) as source:
            source.load()
            image = ImageOps.exif_transpose(source)
            image = _to_rgb(image)
            image = image.resize(SHARE_COVER_SIZE, Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(40003, "封面图片无法处理") from exc
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True, progressive=True)
    return buffer.getvalue()


async def save_cover(upload: UploadFile) -> dict[str, Any]:
    """活动封面：保留原图比例，仅限制长边尺寸。"""
    data = await upload.read(MAX_COVER_BYTES + 1)
    if len(data) > MAX_COVER_BYTES:
        raise AppError(40003, "封面不能超过 5MB")
    if not data:
        raise AppError(40003, "请选择封面图片")

    try:
        with Image.open(BytesIO(data)) as source:
            source.load()
            if source.format not in ALLOWED_FORMATS:
                raise AppError(40003, "封面仅支持 JPG/PNG/WebP")
            image = ImageOps.exif_transpose(source)
            image = _to_rgb(image)
            image = _limit_max_side(image, ACTIVITY_IMAGE_MAX_SIDE)
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(40003, "图片格式不正确") from exc

    now = datetime.now()
    relative_dir = Path("activity") / f"{now:%Y}" / f"{now:%m}"
    target_dir = Path(settings.upload_dir) / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.jpg"
    target = target_dir / filename

    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True, progressive=True)
    target.write_bytes(buffer.getvalue())

    return {
        "url": "/uploads/" + (relative_dir / filename).as_posix(),
        "width": image.size[0],
        "height": image.size[1],
        "size": target.stat().st_size,
    }


async def save_display_image(upload: UploadFile) -> dict[str, Any]:
    """提交后展示图片：拉伸填充为 3:2。"""
    data = await upload.read(MAX_COVER_BYTES + 1)
    if len(data) > MAX_COVER_BYTES:
        raise AppError(40003, "图片不能超过 5MB")
    if not data:
        raise AppError(40003, "请选择图片")

    try:
        with Image.open(BytesIO(data)) as source:
            source.load()
            if source.format not in ALLOWED_FORMATS:
                raise AppError(40003, "图片仅支持 JPG/PNG/WebP")
            image = ImageOps.exif_transpose(source)
            image = _to_rgb(image)
            image = image.resize(COVER_SIZE, Image.Resampling.LANCZOS)
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(40003, "图片格式不正确") from exc

    now = datetime.now()
    relative_dir = Path("activity") / f"{now:%Y}" / f"{now:%m}"
    target_dir = Path(settings.upload_dir) / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.jpg"
    target = target_dir / filename

    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True, progressive=True)
    target.write_bytes(buffer.getvalue())
    return {
        "url": "/uploads/" + (relative_dir / filename).as_posix(),
        "width": COVER_SIZE[0],
        "height": COVER_SIZE[1],
        "size": target.stat().st_size,
    }


async def save_activity_image(upload: UploadFile) -> dict[str, Any]:
    """活动图集图片：保留原图比例，不裁剪不补白，仅限制长边尺寸。"""
    data = await upload.read(MAX_COVER_BYTES + 1)
    if len(data) > MAX_COVER_BYTES:
        raise AppError(40003, "图片不能超过 5MB")
    if not data:
        raise AppError(40003, "请选择图片")

    try:
        with Image.open(BytesIO(data)) as source:
            source.load()
            if source.format not in ALLOWED_FORMATS:
                raise AppError(40003, "图片仅支持 JPG/PNG/WebP")
            image = _to_rgb(ImageOps.exif_transpose(source))
            image = _limit_max_side(image, ACTIVITY_IMAGE_MAX_SIDE)
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(40003, "图片格式不正确") from exc

    now = datetime.now()
    relative_dir = Path("activity") / "gallery" / f"{now:%Y}" / f"{now:%m}"
    target_dir = Path(settings.upload_dir) / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.jpg"
    target = target_dir / filename

    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True, progressive=True)
    target.write_bytes(buffer.getvalue())
    return {
        "url": "/uploads/" + (relative_dir / filename).as_posix(),
        "width": image.size[0],
        "height": image.size[1],
        "size": target.stat().st_size,
    }


async def save_avatar(upload: UploadFile) -> dict[str, Any]:
    data = await upload.read(MAX_COVER_BYTES + 1)
    if len(data) > MAX_COVER_BYTES:
        raise AppError(40003, "头像不能超过 5MB")
    if not data:
        raise AppError(40003, "请选择头像图片")

    try:
        with Image.open(BytesIO(data)) as source:
            source.load()
            if source.format not in ALLOWED_FORMATS:
                raise AppError(40003, "头像仅支持 JPG/PNG/WebP")
            image = ImageOps.exif_transpose(source)
            image = _center_crop(image, AVATAR_RATIO)
            image = _to_rgb(image)
            image = image.resize(AVATAR_SIZE, Image.Resampling.LANCZOS)
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(40003, "图片格式不正确") from exc

    now = datetime.now()
    relative_dir = Path("avatar") / f"{now:%Y}" / f"{now:%m}"
    target_dir = Path(settings.upload_dir) / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.jpg"
    target = target_dir / filename
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True, progressive=True)
    target.write_bytes(buffer.getvalue())
    return {
        "url": "/uploads/" + (relative_dir / filename).as_posix(),
        "width": AVATAR_SIZE[0],
        "height": AVATAR_SIZE[1],
        "size": target.stat().st_size,
    }


BANNER_SIZE = (1200, 800)
BANNER_RATIO = BANNER_SIZE[0] / BANNER_SIZE[1]


async def save_banner(upload: UploadFile) -> dict[str, Any]:
    data = await upload.read(MAX_COVER_BYTES + 1)
    if len(data) > MAX_COVER_BYTES:
        raise AppError(40003, "Banner 图片不能超过 5MB")
    if not data:
        raise AppError(40003, "请选择 Banner 图片")

    try:
        with Image.open(BytesIO(data)) as source:
            source.load()
            if source.format not in ALLOWED_FORMATS:
                raise AppError(40003, "Banner 仅支持 JPG/PNG/WebP")
            image = ImageOps.exif_transpose(source)
            image = _center_crop(image, BANNER_RATIO)
            image = _to_rgb(image)
            image = image.resize(BANNER_SIZE, Image.Resampling.LANCZOS)
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(40003, "图片格式不正确") from exc

    now = datetime.now()
    relative_dir = Path("banner") / f"{now:%Y}" / f"{now:%m}"
    target_dir = Path(settings.upload_dir) / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.jpg"
    target = target_dir / filename

    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True, progressive=True)
    target.write_bytes(buffer.getvalue())
    return {
        "url": "/uploads/" + (relative_dir / filename).as_posix(),
        "width": BANNER_SIZE[0],
        "height": BANNER_SIZE[1],
        "size": target.stat().st_size,
    }


SCRIPT_COVER_SIZE = (1200, 800)
SCRIPT_COVER_RATIO = SCRIPT_COVER_SIZE[0] / SCRIPT_COVER_SIZE[1]


async def save_script_cover(upload: UploadFile) -> dict[str, Any]:
    data = await upload.read(MAX_COVER_BYTES + 1)
    if len(data) > MAX_COVER_BYTES:
        raise AppError(40003, "剧本封面不能超过 5MB")
    if not data:
        raise AppError(40003, "请选择剧本封面图片")

    try:
        with Image.open(BytesIO(data)) as source:
            source.load()
            if source.format not in ALLOWED_FORMATS:
                raise AppError(40003, "剧本封面仅支持 JPG/PNG/WebP")
            image = ImageOps.exif_transpose(source)
            image = _center_crop(image, SCRIPT_COVER_RATIO)
            image = _to_rgb(image)
            image = image.resize(SCRIPT_COVER_SIZE, Image.Resampling.LANCZOS)
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(40003, "图片格式不正确") from exc

    now = datetime.now()
    relative_dir = Path("script") / f"{now:%Y}" / f"{now:%m}"
    target_dir = Path(settings.upload_dir) / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.jpg"
    target = target_dir / filename

    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True, progressive=True)
    target.write_bytes(buffer.getvalue())
    return {
        "url": "/uploads/" + (relative_dir / filename).as_posix(),
        "width": SCRIPT_COVER_SIZE[0],
        "height": SCRIPT_COVER_SIZE[1],
        "size": target.stat().st_size,
    }


SCRIPT_CLUE_IMAGE_MAX_SIDE = 1600


async def save_script_clue_image(upload: UploadFile) -> dict[str, Any]:
    data = await upload.read(MAX_COVER_BYTES + 1)
    if len(data) > MAX_COVER_BYTES:
        raise AppError(40003, "线索图片不能超过 5MB")
    if not data:
        raise AppError(40003, "请选择线索图片")

    try:
        with Image.open(BytesIO(data)) as source:
            source.load()
            if source.format not in ALLOWED_FORMATS:
                raise AppError(40003, "线索图片仅支持 JPG/PNG/WebP")
            image = ImageOps.exif_transpose(source)
            image = _to_rgb(image)
            width, height = image.size
            max_side = max(width, height)
            if max_side > SCRIPT_CLUE_IMAGE_MAX_SIDE:
                scale = SCRIPT_CLUE_IMAGE_MAX_SIDE / max_side
                new_size = (
                    max(1, int(round(width * scale))),
                    max(1, int(round(height * scale))),
                )
                image = image.resize(new_size, Image.Resampling.LANCZOS)
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise AppError(40003, "图片格式不正确") from exc

    now = datetime.now()
    relative_dir = Path("script") / "clues" / f"{now:%Y}" / f"{now:%m}"
    target_dir = Path(settings.upload_dir) / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.jpg"
    target = target_dir / filename

    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True, progressive=True)
    target.write_bytes(buffer.getvalue())
    return {
        "url": "/uploads/" + (relative_dir / filename).as_posix(),
        "width": image.size[0],
        "height": image.size[1],
        "size": target.stat().st_size,
    }


MAX_FORM_FILE_BYTES = 20 * 1024 * 1024
FORM_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
FORM_FILE_EXTENSIONS = {
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".zip",
    ".rar",
    ".txt",
}


async def save_form_file(upload: UploadFile) -> dict[str, Any]:
    data = await upload.read(MAX_FORM_FILE_BYTES + 1)
    if len(data) > MAX_FORM_FILE_BYTES:
        raise AppError(40003, "单个附件不能超过 20MB")
    if not data:
        raise AppError(40003, "请选择需要上传的文件")
    original_name = Path(upload.filename or "file").name
    suffix = Path(original_name).suffix.lower()
    if suffix in FORM_IMAGE_EXTENSIONS:
        try:
            with Image.open(BytesIO(data)) as source:
                source.verify()
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise AppError(40003, "图片格式不正确") from exc
        category = "image"
    elif suffix in FORM_FILE_EXTENSIONS:
        category = "file"
    else:
        raise AppError(40003, "不支持的文件类型")

    now = datetime.now()
    relative_dir = Path("form") / f"{now:%Y}" / f"{now:%m}"
    target_dir = Path(settings.upload_dir) / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{suffix}"
    target = target_dir / filename
    target.write_bytes(data)
    return {
        "url": "/uploads/" + (relative_dir / filename).as_posix(),
        "name": original_name,
        "size": len(data),
        "mimeType": upload.content_type or "application/octet-stream",
        "category": category,
    }
