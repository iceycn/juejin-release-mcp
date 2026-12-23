"""
掘金 API 客户端
封装所有掘金平台 API 调用

接口地址与参数名均按线上实测结果维护（2026-12-23 无凭据探测 + 真实响应样本），
与 `docs/api_testing_conclusions.md` 的历史记录存在出入的地方以本文件为准，
差异说明见 CHANGELOG。
"""

import json
import logging
import ssl
from typing import Optional
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

try:
    import certifi

    _CERTIFI_CAFILE = certifi.where()
except ImportError:
    _CERTIFI_CAFILE = None  # 回退为系统默认 CA（部分环境可能仍报 SSL 错误，请安装 certifi）

from ..config import JuejinConfig
from ..models.request import (
    CreateDraftRequest,
    UpdateDraftRequest,
    PublishArticleRequest,
    ListDraftsRequest,
    ListArticlesRequest,
    ListTagsRequest,
)
from ..models.response import (
    CreateDraftResponse,
    PublishArticleResponse,
    ListDraftsResponse,
    ListArticlesResponse,
    ListCategoriesResponse,
    ListTagsResponse,
    UserInfo,
)

logger = logging.getLogger(__name__)


class JuejinClient:
    """掘金 API 客户端"""

    # ---------- 草稿 ----------
    CREATE_DRAFT_URL = "https://api.juejin.cn/content_api/v1/article_draft/create"
    UPDATE_DRAFT_URL = "https://api.juejin.cn/content_api/v1/article_draft/update"
    DELETE_DRAFT_URL = "https://api.juejin.cn/content_api/v1/article_draft/delete"
    DRAFT_DETAIL_URL = "https://api.juejin.cn/content_api/v1/article_draft/detail"
    # 注意是 list_by_user 不是 list（后者实测返回「请求路由不存在」）
    LIST_DRAFTS_URL = "https://api.juejin.cn/content_api/v1/article_draft/list_by_user"

    # ---------- 文章 ----------
    PUBLISH_ARTICLE_URL = "https://api.juejin.cn/content_api/v1/article/publish"
    DELETE_ARTICLE_URL = "https://api.juejin.cn/content_api/v1/article/delete"
    GET_ARTICLE_URL = "https://api.juejin.cn/content_api/v1/article/detail"
    LIST_ARTICLES_URL = "https://api.juejin.cn/content_api/v1/article/list_by_user"
    # 说明：不存在 content_api/v1/article/update 路由（实测「请求路由不存在」，
    # 前端 bundle 中也没有）。更新已发布文章只能走
    # article/detail（取 draft_id）→ article_draft/update → article/publish，
    # 见 update_article()。

    # ---------- 分类标签 ----------
    LIST_CATEGORIES_URL = "https://api.juejin.cn/tag_api/v1/query_category_list"
    # 搜索与分页是同一个接口，靠 key_word 区分；
    # recommend_api/v1/tag/recommend/search 路由已失效，故不再单独定义。
    LIST_TAGS_URL = "https://api.juejin.cn/tag_api/v1/query_tag_list"

    # ---------- 用户信息 ----------
    # 注意是 user/get 不是 user/info（后者实测返回「请求路由不存在」），
    # 且必须用 GET（同路径 POST 同样返回「请求路由不存在」）。
    USER_INFO_URL = "https://api.juejin.cn/user_api/v1/user/get"

    # article/detail 必须携带 client_type，且 article_id 必须是字符串
    CLIENT_TYPE = 2608

    ARTICLE_LINK_TEMPLATE = "https://juejin.cn/post/%s"

    def __init__(self, config: Optional[JuejinConfig] = None):
        self.config = config or JuejinConfig.from_env()
        self.config.validate()

    def _build_aid_uuid_url(self, base_url: str, extra_params: Optional[list[str]] = None) -> str:
        """与浏览器一致：在 create/update/publish/list 等接口上附加 aid、uuid（及可选参数）。"""
        params: list[str] = []
        if self.config.aid:
            params.append(f"aid={self.config.aid}")
        if self.config.uuid:
            params.append(f"uuid={self.config.uuid}")
        if extra_params:
            params.extend(extra_params)
        if not params:
            return base_url
        return f"{base_url}?{'&'.join(params)}"

    def _get_headers(self) -> dict:
        """获取请求头（贴近创作者中心请求，便于与 Cookie 配合通过校验）"""
        h = {
            "Cookie": self.config.cookie,
            "Content-Type": "application/json",
            "Accept": "*/*",
            "Origin": "https://juejin.cn",
            "Referer": "https://juejin.cn/",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
        }
        if self.config.csrf_token:
            h["x-secsdk-csrf-token"] = self.config.csrf_token
        return h

    def _request(self, url: str, data: Optional[dict] = None, method: str = "POST") -> dict:
        """发送 HTTP 请求

        Args:
            url: 完整 URL（含 query）
            data: 请求体；GET 请求必须为 None（urllib 在 data 非空时会把 method 改写为 POST）
            method: HTTP 方法，默认 POST
        """
        headers = self._get_headers()
        body = json.dumps(data).encode("utf-8") if data is not None else None

        request = Request(url, data=body, headers=headers, method=method)

        try:
            if _CERTIFI_CAFILE:
                ssl_ctx = ssl.create_default_context(cafile=_CERTIFI_CAFILE)
            else:
                ssl_ctx = ssl.create_default_context()
            with urlopen(request, timeout=self.config.timeout, context=ssl_ctx) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as e:
            logger.error(f"HTTP error: {e.code} - {e.reason}")
            return {"err_no": e.code, "err_msg": f"HTTP error: {e.reason}"}
        except URLError as e:
            logger.error(f"URL error: {e.reason}")
            return {"err_no": -1, "err_msg": f"Network error: {e.reason}"}
        except Exception as e:
            logger.error(f"Request failed: {e}")
            return {"err_no": -1, "err_msg": str(e)}

    # ==================== 草稿管理 ====================

    def create_draft(self, req: CreateDraftRequest) -> CreateDraftResponse:
        """创建草稿"""
        data = req.to_api_dict()
        # 设置默认值
        if not data.get("category_id"):
            data["category_id"] = self.config.default_category_id
        if not data.get("tag_ids"):
            data["tag_ids"] = [self.config.default_tag_id]

        url = self._build_aid_uuid_url(self.CREATE_DRAFT_URL)
        result = self._request(url, data)
        return CreateDraftResponse.from_dict(result)

    def update_draft(self, req: UpdateDraftRequest) -> CreateDraftResponse:
        """更新草稿（URL 需带 aid、uuid，与网页 article_draft/update?aid=&uuid= 一致）"""
        data = req.to_api_dict()
        url = self._build_aid_uuid_url(self.UPDATE_DRAFT_URL)
        result = self._request(url, data)
        return CreateDraftResponse.from_dict(result)

    def delete_draft(self, draft_id: str) -> dict:
        """删除草稿

        注意：参数名是 `draft_id`（不是 `id`）。`article_draft/update` 用 `id`，
        两者正好相反，很容易写混；传 `id` 实测返回 err_no=2「参数错误」。
        """
        data = {"draft_id": str(draft_id)}
        result = self._request(self._build_aid_uuid_url(self.DELETE_DRAFT_URL), data)
        return {
            "success": result.get("err_no") == 0,
            "draft_id": str(draft_id),
            "error": result.get("err_msg") if result.get("err_no") != 0 else None,
        }

    def list_drafts(self, req: Optional[ListDraftsRequest] = None) -> ListDraftsResponse:
        """获取草稿列表（article_draft/list_by_user）"""
        req = req or ListDraftsRequest()
        data = req.to_api_dict()
        url = self._build_aid_uuid_url(self.LIST_DRAFTS_URL)
        result = self._request(url, data)
        return ListDraftsResponse.from_dict(result)

    # ==================== 文章管理 ====================

    def publish_article(self, req: PublishArticleRequest) -> PublishArticleResponse:
        """发布文章（URL 需带 aid、uuid，与网页 article/publish?aid=&uuid= 一致）"""
        url = self._build_aid_uuid_url(self.PUBLISH_ARTICLE_URL)
        data = req.to_api_dict()
        result = self._request(url, data)
        return PublishArticleResponse.from_dict(result, self.ARTICLE_LINK_TEMPLATE)

    def get_article(self, article_id: str) -> dict:
        """获取文章详情

        实测参数要求：`article_id` 必须是**字符串**，且必须携带 `client_type`；
        缺 `client_type` 返回 err_no=2「参数错误」，`article_id` 传整数返回
        err_no=404「内容为空」。
        """
        data = {"article_id": str(article_id), "client_type": self.CLIENT_TYPE}
        result = self._request(self._build_aid_uuid_url(self.GET_ARTICLE_URL), data)

        if result.get("err_no") != 0:
            return {
                "success": False,
                "error": result.get("err_msg", ""),
                "code": result.get("err_no"),
            }

        payload = result.get("data")
        if not isinstance(payload, dict):
            return {"success": False, "error": "响应缺少 data", "code": result.get("err_no")}

        info = payload.get("article_info")
        info = info if isinstance(info, dict) else {}
        author = payload.get("author_user_info")
        author = author if isinstance(author, dict) else {}

        return {
            "success": True,
            "article_id": str(info.get("article_id") or payload.get("article_id") or article_id),
            "draft_id": str(info.get("draft_id") or ""),
            "title": info.get("title", ""),
            "brief_content": info.get("brief_content", ""),
            "mark_content": info.get("mark_content", ""),
            "category_id": info.get("category_id", ""),
            "tag_ids": info.get("tag_ids") or [],
            "cover_image": info.get("cover_image", ""),
            "status": info.get("status"),
            "audit_status": info.get("audit_status"),
            "view_count": info.get("view_count", 0),
            "digg_count": info.get("digg_count", 0),
            "comment_count": info.get("comment_count", 0),
            "collect_count": info.get("collect_count", 0),
            "ctime": info.get("ctime", ""),
            "rtime": info.get("rtime", ""),
            "mtime": info.get("mtime", ""),
            "author": {
                "user_id": str(author.get("user_id", "")),
                "user_name": author.get("user_name", ""),
                "avatar_large": author.get("avatar_large", ""),
            },
            "category": payload.get("category") or {},
            "tags": payload.get("tags") or [],
        }

    def list_articles(self, req: Optional[ListArticlesRequest] = None) -> ListArticlesResponse:
        """获取文章列表"""
        req = req or ListArticlesRequest()
        data = req.to_api_dict()

        url = self._build_aid_uuid_url(self.LIST_ARTICLES_URL, extra_params=["spider=0"])

        result = self._request(url, data)
        return ListArticlesResponse.from_dict(result)

    def update_article(self, article_id: str, **kwargs) -> dict:
        """更新已发布的文章

        掘金**不存在** `content_api/v1/article/update` 路由（实测返回「请求路由不存在」，
        前端 bundle 中也没有对应调用）。已发布文章在 `article/detail` 里仍保有
        `draft_id`，因此更新走创作者中心「保存修改后发布」的同一条链路：

            article/detail（取 draft_id）→ article_draft/update → article/publish

        Args:
            article_id: 文章 ID
            **kwargs: title / mark_content / brief_content / category_id / tag_ids 等
        """
        detail = self.get_article(article_id)
        if not detail.get("success"):
            return {
                "success": False,
                "error": detail.get("error", "获取文章详情失败"),
                "code": detail.get("code"),
            }

        draft_id = detail.get("draft_id") or ""
        if not draft_id:
            return {
                "success": False,
                "error": "文章详情未返回 draft_id，无法走草稿更新链路",
                "code": -1,
            }

        content = kwargs.get("mark_content")
        update_resp = self.update_draft(UpdateDraftRequest(
            draft_id=draft_id,
            title=kwargs.get("title"),
            content=content,
            description=kwargs.get("brief_content"),
            category_id=kwargs.get("category_id"),
            tag_ids=kwargs.get("tag_ids"),
            cover_image=kwargs.get("cover_image"),
            edit_type=kwargs.get("edit_type", 10),
        ))
        if not update_resp.success:
            return {
                "success": False,
                "error": update_resp.err_msg,
                "code": update_resp.err_no,
                "draft_id": draft_id,
            }

        # 未传正文时用详情里的正文长度估算 origin_word_count
        origin_word_count = kwargs.get("origin_word_count")
        if origin_word_count is None:
            body = content if content is not None else detail.get("mark_content", "")
            origin_word_count = len(body)

        pub_resp = self.publish_article(PublishArticleRequest(
            draft_id=draft_id,
            origin_word_count=origin_word_count,
            encrypted_word_count=kwargs.get("encrypted_word_count"),
        ))
        if not pub_resp.success:
            return {
                "success": False,
                "error": pub_resp.err_msg,
                "code": pub_resp.err_no,
                "draft_id": draft_id,
            }

        return {
            "success": True,
            "article_id": pub_resp.article_id or detail.get("article_id"),
            "draft_id": draft_id,
            "link": pub_resp.link,
        }

    def delete_article(self, article_id: str) -> dict:
        """删除文章"""
        data = {"article_id": str(article_id)}
        result = self._request(self._build_aid_uuid_url(self.DELETE_ARTICLE_URL), data)
        return {
            "success": result.get("err_no") == 0,
            "article_id": str(article_id),
            "error": result.get("err_msg") if result.get("err_no") != 0 else None,
        }

    # ==================== 分类标签 ====================

    def list_categories(self) -> ListCategoriesResponse:
        """获取分类列表"""
        result = self._request(self.LIST_CATEGORIES_URL, {})
        return ListCategoriesResponse.from_dict(result)

    def list_tags(self, req: Optional[ListTagsRequest] = None) -> ListTagsResponse:
        """获取标签列表（搜索与分页同为 query_tag_list，靠 key_word 区分）"""
        req = req or ListTagsRequest()
        data = req.to_api_dict()
        result = self._request(self.LIST_TAGS_URL, data)
        return ListTagsResponse.from_dict(result)

    # ==================== 用户信息 ====================

    def get_user_info(self) -> UserInfo:
        """获取当前登录用户信息（user/get 必须用 GET，不传 user_id 即当前登录用户）"""
        url = self._build_aid_uuid_url(self.USER_INFO_URL)
        result = self._request(url, None, method="GET")
        return UserInfo.from_dict(result)
