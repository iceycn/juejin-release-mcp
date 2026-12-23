"""
响应数据模型

掘金接口的 `data` 字段形态不统一：多数列表接口的 `data` 直接是数组、`count`
挂在顶层；分类/标签的名称在 `item.category` / `item.tag` 里；文章列表的字段在
`item.article_info` 里；出错时 `data` 可能是 `null` 或空字符串。

因此所有 `from_dict` 一律走本模块的容错取值函数，不直接链式 `.get()`。
"""

from dataclasses import dataclass, field
from typing import Any, Optional


# ==================== 容错取值 ====================

def _as_dict(value: Any) -> dict:
    """非 dict 一律当作空 dict，避免 `'list' object has no attribute 'get'`。"""
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _int(value: Any, default: int = 0) -> int:
    """数字字段容错：接口可能返回 null / 字符串 / dict。"""
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return default
    return default


def _str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, str):
        return value
    return str(value)


def _pick(source: dict, *keys: str) -> Any:
    """按顺序取第一个非 None 的键值（用于「真实字段名优先、旧字段名兜底」）。"""
    for key in keys:
        value = source.get(key)
        if value is not None:
            return value
    return None


def _items(raw: Any, *nested_keys: str) -> list:
    """取列表元素。

    - `data` 是数组 → 直接用（真实结构）
    - `data` 是 dict → 依次尝试 `nested_keys`（兼容旧的双层嵌套结构）
    - 其余（null / 字符串 / 缺失）→ 空列表
    """
    if not isinstance(raw, dict):
        return []
    payload = raw.get("data")
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in nested_keys:
            value = payload.get(key)
            if isinstance(value, list):
                return value
    return []


def _total(raw: Any) -> int:
    """总数：先看顶层 `count`，再看 `data.count`。"""
    if not isinstance(raw, dict):
        return 0
    top = raw.get("count")
    if top is not None:
        return _int(top)
    payload = raw.get("data")
    if isinstance(payload, dict):
        return _int(payload.get("count"))
    return 0


def _has_more(raw: Any) -> bool:
    if not isinstance(raw, dict):
        return False
    top = raw.get("has_more")
    if top is not None:
        return bool(top)
    payload = raw.get("data")
    if isinstance(payload, dict):
        return bool(payload.get("has_more"))
    return False


def _err(raw: Any) -> tuple[int, str]:
    if not isinstance(raw, dict):
        return -1, "响应不是 JSON 对象"
    return _int(raw.get("err_no"), 0), _str(raw.get("err_msg"))


# ==================== 基础 ====================

@dataclass
class ApiResponse:
    """API 响应基类"""
    err_no: int = 0
    err_msg: str = ""

    @property
    def success(self) -> bool:
        return self.err_no == 0


@dataclass
class CreateDraftResponse(ApiResponse):
    """创建草稿响应"""
    draft_id: str = ""
    article_id: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "CreateDraftResponse":
        err_no, err_msg = _err(data)
        payload = _as_dict(_as_dict(data).get("data"))
        return cls(
            err_no=err_no,
            err_msg=err_msg,
            draft_id=_str(payload.get("id")),
            article_id=_str(payload.get("article_id")),
        )


@dataclass
class PublishArticleResponse(ApiResponse):
    """发布文章响应"""
    article_id: str = ""
    link: str = ""

    @classmethod
    def from_dict(cls, data: dict, article_link_template: str = "https://juejin.cn/post/%s") -> "PublishArticleResponse":
        err_no, err_msg = _err(data)
        payload = _as_dict(_as_dict(data).get("data"))
        article_id = _str(payload.get("article_id"))
        return cls(
            err_no=err_no,
            err_msg=err_msg,
            article_id=article_id,
            link=article_link_template % article_id if article_id else "",
        )


# ==================== 草稿列表 ====================

@dataclass
class DraftItem:
    """草稿项"""
    id: str
    title: str
    content: str = ""
    brief_content: str = ""
    category_id: str = ""
    tag_ids: list[str] = field(default_factory=list)
    ctime: str = ""
    mtime: str = ""
    status: int = 0


@dataclass
class ListDraftsResponse(ApiResponse):
    """草稿列表响应

    真实结构：`data` 是数组，`count` 在顶层。
    """
    drafts: list[DraftItem] = field(default_factory=list)
    total: int = 0
    has_more: bool = False

    @classmethod
    def from_dict(cls, data: dict) -> "ListDraftsResponse":
        err_no, err_msg = _err(data)
        drafts = []
        for item in _items(data, "data", "drafts", "list"):
            item = _as_dict(item)
            drafts.append(DraftItem(
                id=_str(item.get("id")),
                title=_str(item.get("title")),
                content=_str(item.get("mark_content")),
                brief_content=_str(item.get("brief_content")),
                category_id=_str(item.get("category_id")),
                tag_ids=[_str(t) for t in _as_list(item.get("tag_ids"))],
                ctime=_str(item.get("ctime")),
                mtime=_str(item.get("mtime")),
                status=_int(item.get("status")),
            ))
        return cls(
            err_no=err_no,
            err_msg=err_msg,
            drafts=drafts,
            total=_total(data),
            has_more=_has_more(data),
        )


# ==================== 文章列表 ====================

@dataclass
class ArticleItem:
    """文章项"""
    article_id: str
    title: str
    content: str = ""
    brief_content: str = ""
    category_id: str = ""
    tag_ids: list[str] = field(default_factory=list)
    view_count: int = 0
    digg_count: int = 0
    comment_count: int = 0
    collect_count: int = 0
    ctime: str = ""
    rtime: str = ""
    mtime: str = ""
    status: int = 0
    audit_status: int = 0
    cover_image: str = ""
    draft_id: str = ""


@dataclass
class ListArticlesResponse(ApiResponse):
    """文章列表响应

    真实结构：`data` 是数组，`count` / `has_more` 在顶层；元素顶层几乎只有
    `article_id` 和一个 dict 形态的 `status`，真实字段都在 `item.article_info` 里。
    """
    articles: list[ArticleItem] = field(default_factory=list)
    total: int = 0
    has_more: bool = False

    @classmethod
    def from_dict(cls, data: dict) -> "ListArticlesResponse":
        err_no, err_msg = _err(data)
        articles = []
        for raw_item in _items(data, "data", "articles", "list"):
            raw_item = _as_dict(raw_item)
            # 优先取 article_info；缺失时回退到元素自身以兼容扁平结构
            info = _as_dict(raw_item.get("article_info")) or raw_item

            # tag_ids 可能为 null，此时回退到 item.tags[].tag_id
            tag_ids = info.get("tag_ids")
            if not isinstance(tag_ids, list):
                tag_ids = [
                    _as_dict(t).get("tag_id")
                    for t in _as_list(raw_item.get("tags"))
                    if _as_dict(t).get("tag_id") is not None
                ]

            articles.append(ArticleItem(
                article_id=_str(_pick(info, "article_id") or raw_item.get("article_id")),
                title=_str(info.get("title")),
                content=_str(info.get("mark_content")),
                brief_content=_str(info.get("brief_content")),
                category_id=_str(info.get("category_id")),
                tag_ids=[_str(t) for t in _as_list(tag_ids)],
                view_count=_int(info.get("view_count")),
                digg_count=_int(info.get("digg_count")),
                comment_count=_int(info.get("comment_count")),
                collect_count=_int(info.get("collect_count")),
                ctime=_str(info.get("ctime")),
                rtime=_str(info.get("rtime")),
                mtime=_str(info.get("mtime")),
                # 顶层 status 是 {"push_status": 0} 形态的 dict，只有 article_info.status 是 int
                status=_int(info.get("status")),
                audit_status=_int(info.get("audit_status")),
                cover_image=_str(info.get("cover_image")),
                draft_id=_str(info.get("draft_id")),
            ))
        return cls(
            err_no=err_no,
            err_msg=err_msg,
            articles=articles,
            total=_total(data),
            has_more=_has_more(data),
        )


# ==================== 分类 ====================

@dataclass
class CategoryItem:
    """分类项"""
    category_id: str
    category_name: str
    category_url: str = ""


@dataclass
class ListCategoriesResponse(ApiResponse):
    """分类列表响应

    真实结构：`data` 是数组；分类名在 `item.category.category_name`，
    元素顶层只有 `category_id`。
    """
    categories: list[CategoryItem] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "ListCategoriesResponse":
        err_no, err_msg = _err(data)
        categories = []
        for raw_item in _items(data, "categories", "data", "list"):
            raw_item = _as_dict(raw_item)
            # 优先取 item.category，缺失时回退到元素自身以兼容扁平结构
            detail = _as_dict(raw_item.get("category")) or raw_item
            categories.append(CategoryItem(
                category_id=_str(_pick(detail, "category_id") or raw_item.get("category_id")),
                category_name=_str(detail.get("category_name")),
                category_url=_str(detail.get("category_url")),
            ))
        return cls(err_no=err_no, err_msg=err_msg, categories=categories)


# ==================== 标签 ====================

@dataclass
class TagItem:
    """标签项"""
    tag_id: str
    tag_name: str
    tag_url: str = ""
    article_count: int = 0


@dataclass
class ListTagsResponse(ApiResponse):
    """标签列表响应

    真实结构：`data` 是数组，`count` / `has_more` / `cursor` 在顶层；
    标签名在 `item.tag.tag_name`，文章数在 `item.tag.post_article_count`。
    """
    tags: list[TagItem] = field(default_factory=list)
    total: int = 0
    has_more: bool = False
    next_cursor: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "ListTagsResponse":
        err_no, err_msg = _err(data)
        tags = []
        for raw_item in _items(data, "tags", "data", "list"):
            raw_item = _as_dict(raw_item)
            detail = _as_dict(raw_item.get("tag")) or raw_item
            tags.append(TagItem(
                tag_id=_str(_pick(detail, "tag_id") or raw_item.get("tag_id")),
                tag_name=_str(detail.get("tag_name")),
                tag_url=_str(detail.get("tag_url")),
                article_count=_int(_pick(detail, "post_article_count", "article_count")),
            ))
        return cls(
            err_no=err_no,
            err_msg=err_msg,
            tags=tags,
            total=_total(data),
            has_more=_has_more(data),
            next_cursor=_str(_as_dict(data).get("cursor")),
        )


# ==================== 用户信息 ====================

@dataclass
class UserInfo(ApiResponse):
    """用户信息

    真实字段名与旧实现不一致：`avatar_large`（不是 `avatar_url`）、
    `post_article_count`（不是 `article_count`）、`got_digg_count`（不是 `digg_count`）。
    解析时真实字段名优先，旧字段名兜底。
    """
    user_id: str = ""
    user_name: str = ""
    avatar_url: str = ""
    company: str = ""
    job_title: str = ""
    description: str = ""
    level: int = 0
    power: int = 0
    article_count: int = 0
    digg_count: int = 0
    view_count: int = 0
    follower_count: int = 0
    followee_count: int = 0
    can_tag_cnt: int = 0

    @classmethod
    def from_dict(cls, data: dict) -> "UserInfo":
        err_no, err_msg = _err(data)
        user_data = _as_dict(_as_dict(data).get("data"))
        # user/get 把 can_tag_cnt 放在顶层；author_user_info 里放在 user_priv_info 下
        priv = _as_dict(user_data.get("user_priv_info"))
        return cls(
            err_no=err_no,
            err_msg=err_msg,
            user_id=_str(user_data.get("user_id")),
            user_name=_str(user_data.get("user_name")),
            avatar_url=_str(_pick(user_data, "avatar_large", "avatar_url")),
            company=_str(user_data.get("company")),
            job_title=_str(user_data.get("job_title")),
            description=_str(user_data.get("description")),
            level=_int(user_data.get("level")),
            power=_int(user_data.get("power")),
            article_count=_int(_pick(user_data, "post_article_count", "article_count")),
            digg_count=_int(_pick(user_data, "got_digg_count", "digg_count")),
            view_count=_int(_pick(user_data, "got_view_count", "view_count")),
            follower_count=_int(user_data.get("follower_count")),
            followee_count=_int(user_data.get("followee_count")),
            can_tag_cnt=_int(_pick(user_data, "can_tag_cnt") or priv.get("can_tag_cnt")),
        )
