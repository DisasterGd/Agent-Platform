"""文件上传与下载接口（v0.2 起；v0.5 起同时登记资料库）。

上传即登记为“未归类”条目，发送消息时由 ChatService 补写会话/项目归属；
下载走磁盘真实名，但显示名取资料库里的 filename，所以重命名后下载得到新名字。
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from agent_platform.infrastructure.filetypes import (
    content_type_for,
    inline_safe_media_type,
)
from agent_platform.infrastructure.storage.local import get_storage
from agent_platform.services.knowledge_service import KnowledgeService
from agent_platform.services.library_service import LibraryService
from apps.api.dependencies import get_current_user_id, get_db

router = APIRouter(tags=["files"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20MB


@router.post("/files", status_code=201)
async def upload_file(
    file: Annotated[UploadFile, File()],
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict:
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件过大，最大支持 20MB")
    name = file.filename or "file"
    stored = get_storage().save(
        category="uploads",
        filename=name,
        content=content,
        content_type=file.content_type or content_type_for(name),
        user_id=user_id,  # v0.7：落进请求者自己的目录（u{user_id}/）
    )
    # 登记资料库：上传此刻还不知道会进哪个会话，归属在发送消息时补写
    asset = LibraryService(db).register_saved(stored, user_id=user_id, source="upload")
    # v0.6.1 知识库：上传即尝试切块（图片/二进制自然跳过；异常只吞断，绝不阻断上传）
    KnowledgeService(db, user_id=user_id).auto_index(int(asset["id"]))
    return {**stored.to_dict(), "asset_id": asset["id"], "kind_label": asset["kind_label"]}


@router.get("/files/{category}/{name}")
def download_file(
    category: str,
    name: str,
    inline: bool = Query(False, description="true=浏览器内预览（图像/音视频/文本），false=作为附件下载"),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> FileResponse:
    """下载/预览：URL 形状不变（历史链接承诺延续），但**按请求者定位磁盘文件**——

    v0.7 per-user 目录本身就是归属边界：A 的链接在 B 的会话里解析到 B 的目录 → 找不到 → 404。
    v0.9.8 安全加固（审计 CRITICAL #1）：MIME 以落盘真名 `name`（stored_name，不可变）为准，
    可被重命名的 display 名只决定下载文件名；`?inline=true` 仅对白名单类型放行
    （位图/音视频/纯文本/PDF），HTML/SVG/XML 等同源可执行类型一律强制 attachment。
    """
    storage = get_storage()
    if category not in ("uploads", "generated"):
        raise HTTPException(status_code=404, detail="文件不存在")
    path = storage.resolve(category, name, user_id)
    if path is None:
        raise HTTPException(status_code=404, detail="文件不存在")
    display = LibraryService(db).display_name(category, name, user_id) or name
    media_type = content_type_for(name)
    disposition = "attachment"
    if inline:
        safe = inline_safe_media_type(name)
        if safe is not None:
            disposition = "inline"
            media_type = safe
    return FileResponse(
        path,
        filename=display,
        media_type=media_type,
        content_disposition_type=disposition,
    )
