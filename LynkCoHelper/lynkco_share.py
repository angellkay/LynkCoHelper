()=>{
const old=`def _find_article(value) -> dict:
    """递归查找广场文章流中第一个“文章”类型内容，返回 {"articleId", "title"}，未找到则返回空 dict。"""
    if isinstance(value, dict):
        article_id = value.get("articleId")
        content_type = value.get("contentType") or value.get("contentTypeCode")
        if article_id and (not content_type or content_type in ("文章", "article")):
            return {"articleId": str(article_id), "title": str(value.get("title") or "")}
        for child in value.values():
            found = _find_article(child)
            if found:
                return found
    elif isinstance(value, list):
        for item in value:
            found = _find_article(item)
            if found:
                return found
    return {}
`;
const replacement=`def _find_article(value) -> dict:
    """
    兼容探索广场接口不同版本的文章节点字段。
    优先依据明确的文章类型识别；旧版仅有 articleId/title 的节点仍兼容。
    对只有通用 id 的节点，必须有明确的文章类型，避免把视频/动态误当文章。
    """
    if isinstance(value, dict):
        type_keys = (
            "contentType", "contentTypeCode", "contentTypeName",
            "contentTypeDesc", "typeName", "moduleTypeName",
        )
        type_values = [str(value.get(k) or "").strip().lower() for k in type_keys if value.get(k) is not None]
        has_type = any(type_values)
        is_article = any(("文章" in v) or ("article" in v) for v in type_values)
        is_other_type = has_type and not is_article

        id_value = value.get("articleId") or value.get("contentId")
        if not id_value and is_article:
            id_value = value.get("id") or value.get("businessId")

        title_value = (
            value.get("title") or value.get("articleTitle")
            or value.get("contentTitle") or value.get("dynamicTitle")
        )

        # 兼容 articleId + title 的旧结构；新结构需有明确文章类型。
        legacy_article_node = bool(value.get("articleId") and title_value and not has_type)
        typed_article_node = bool(id_value and title_value and is_article)
        if not is_other_type and (legacy_article_node or typed_article_node):
            return {"articleId": str(id_value), "title": str(title_value).strip()}

        for child in value.values():
            found = _find_article(child)
            if found:
                return found
    elif isinstance(value, list):
        for item in value:
            found = _find_article(item)
            if found:
                return found
    return {}


def _describe_article_response(value, depth: int = 0) -> str:
    """只输出响应结构的字段名和容器类型，不输出用户内容、标题或 ID。"""
    if depth >= 3:
        return type(value).__name__
    if isinstance(value, dict):
        parts = []
        for key, child in list(value.items())[:30]:
            if isinstance(child, (dict, list)):
                parts.append(f"{key}: {_describe_article_response(child, depth + 1)}")
            else:
                parts.append(f"{key}: {type(child).__name__}")
        return "{" + ", ".join(parts) + "}"
    if isinstance(value, list):
        if not value:
            return "list[empty]"
        return f"list[{len(value)}] -> " + _describe_article_response(value[0], depth + 1)
    return type(value).__name__
`;
if(!arguments.length) return "";
return arguments[0];
}