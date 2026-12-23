"""回归测试：客户端请求构造（issue #2B、#4）。

用假 `_request` 捕获实际发出的 URL / body / method，不发起任何网络请求。
"""

import json

import pytest

from user_juejin.clients import juejin_client as client_mod
from user_juejin.clients.juejin_client import JuejinClient
from user_juejin.config import JuejinConfig
from user_juejin.models.request import (
    ListArticlesRequest,
    ListDraftsRequest,
    ListTagsRequest,
    PublishArticleRequest,
    UpdateDraftRequest,
)


@pytest.fixture()
def client(monkeypatch):
    calls = []

    def fake_request(self, url, data=None, method="POST"):
        calls.append({"url": url, "data": data, "method": method})
        return {"err_no": 0, "err_msg": "success", "data": {}}

    monkeypatch.setattr(JuejinClient, "_request", fake_request)
    c = JuejinClient(JuejinConfig(cookie="sessionid=fake"))
    c.calls = calls
    return c


def make_client(monkeypatch, responses):
    """让 _request 按顺序返回预设响应。"""
    seq = iter(responses)

    def fake_request(self, url, data=None, method="POST"):
        return next(seq)

    monkeypatch.setattr(JuejinClient, "_request", fake_request)
    return JuejinClient(JuejinConfig(cookie="x"))


# ---------------------------------------------------------------- 路由（issue #2B）

class TestEndpointRoutes:
    def test_list_drafts_uses_list_by_user(self):
        assert JuejinClient.LIST_DRAFTS_URL.endswith("/content_api/v1/article_draft/list_by_user")

    def test_dead_search_tags_route_not_referenced(self):
        """recommend_api/v1/tag/recommend/search 路由已失效，不应再被引用"""
        assert not hasattr(JuejinClient, "SEARCH_TAGS_URL")

    def test_user_info_uses_user_get(self):
        assert JuejinClient.USER_INFO_URL.endswith("/user_api/v1/user/get")

    def test_dead_update_article_route_not_referenced(self):
        """content_api/v1/article/update 路由不存在，不应再被引用"""
        assert not hasattr(JuejinClient, "UPDATE_ARTICLE_URL")

    def test_get_article_detail_url(self):
        assert JuejinClient.GET_ARTICLE_URL.endswith("/content_api/v1/article/detail")

    def test_tag_search_uses_same_endpoint_as_list(self, client):
        """搜索与分页是同一接口，靠 key_word 区分"""
        client.list_tags(ListTagsRequest(keyword="MCP"))
        assert client.calls[-1]["url"] == JuejinClient.LIST_TAGS_URL
        assert client.calls[-1]["data"]["key_word"] == "MCP"


# ---------------------------------------------------------------- 参数名（issue #4A）

class TestDeleteDraft:
    def test_uses_draft_id_not_id(self, client):
        client.delete_draft("DRAFT123")
        assert client.calls[-1]["data"] == {"draft_id": "DRAFT123"}
        assert "id" not in client.calls[-1]["data"]

    def test_update_draft_still_uses_id(self, client):
        """article_draft/update 用 id（与 delete 相反，容易写混）"""
        client.update_draft(UpdateDraftRequest(draft_id="DRAFT123", title="t"))
        assert client.calls[-1]["data"]["id"] == "DRAFT123"
        assert "draft_id" not in client.calls[-1]["data"]

    def test_delete_draft_reports_success(self, client):
        result = client.delete_draft("D1")
        assert result["success"] is True
        assert result["error"] is None

    def test_delete_draft_reports_error(self, monkeypatch):
        c = make_client(monkeypatch, [{"err_no": 2, "err_msg": "参数错误", "data": None}])
        result = c.delete_draft("D1")
        assert result["success"] is False
        assert result["error"] == "参数错误"


# ---------------------------------------------------------------- 分页（issue #4B）

class TestListTagsPagination:
    def test_uses_cursor_limit_sort_type(self, client):
        client.list_tags(ListTagsRequest(page=1, page_size=10))
        data = client.calls[-1]["data"]
        assert data["cursor"] == "0"
        assert data["limit"] == 10
        assert data["sort_type"] == 1
        assert "page_no" not in data
        assert "page_size" not in data

    @pytest.mark.parametrize("page,expected", [(1, "0"), (2, "10"), (3, "20"), (0, "0"), (-5, "0")])
    def test_cursor_is_offset_not_page_number(self, client, page, expected):
        client.list_tags(ListTagsRequest(page=page, page_size=10))
        assert client.calls[-1]["data"]["cursor"] == expected

    def test_no_keyword_sends_empty_key_word(self, client):
        client.list_tags(ListTagsRequest())
        assert client.calls[-1]["data"]["key_word"] == ""

    def test_keyword_none_is_not_forwarded_as_none(self, client):
        client.list_tags(ListTagsRequest(keyword=None))
        assert client.calls[-1]["data"]["key_word"] == ""


# ---------------------------------------------------------------- get_article（额外发现）

class TestGetArticle:
    def test_sends_article_id_str_and_client_type(self, client):
        client.get_article("7684439645419307035")
        data = client.calls[-1]["data"]
        assert data["article_id"] == "7684439645419307035"
        assert isinstance(data["article_id"], str)
        assert data["client_type"] == 2608

    def test_coerces_int_article_id_to_str(self, client):
        client.get_article(7684439645419307035)
        assert isinstance(client.calls[-1]["data"]["article_id"], str)

    def test_returns_normalized_article(self, monkeypatch):
        raw = {
            "err_no": 0,
            "err_msg": "success",
            "data": {
                "article_id": "1",
                "article_info": {
                    "article_id": "1", "title": "T", "mark_content": "# body",
                    "draft_id": "9", "tag_ids": [3], "status": 2, "audit_status": 2,
                },
                "author_user_info": {"user_id": "2", "user_name": "u", "avatar_large": "a"},
                "category": {"category_id": "c", "category_name": "后端"},
                "tags": [{"tag_id": "3", "tag_name": "MCP"}],
            },
        }
        c = make_client(monkeypatch, [raw])
        result = c.get_article("1")
        assert result["success"] is True
        assert result["article_id"] == "1"
        assert result["title"] == "T"
        assert result["draft_id"] == "9"
        assert result["mark_content"] == "# body"
        assert result["status"] == 2
        assert result["author"]["user_name"] == "u"
        assert result["tags"] == [{"tag_id": "3", "tag_name": "MCP"}]

    def test_error_response_passthrough(self, monkeypatch):
        c = make_client(monkeypatch, [{"err_no": 2, "err_msg": "参数错误", "data": None}])
        result = c.get_article("1")
        assert result["success"] is False
        assert result["error"] == "参数错误"

    def test_missing_data_is_not_crash(self, monkeypatch):
        c = make_client(monkeypatch, [{"err_no": 0, "err_msg": "success", "data": None}])
        result = c.get_article("1")
        assert result["success"] is False


# ---------------------------------------------------------------- get_user_info（issue #2B）

class TestGetUserInfo:
    def test_request_uses_get_without_body(self, monkeypatch):
        captured = {}

        def fake(self, url, data=None, method="POST"):
            captured.update(url=url, data=data, method=method)
            return {"err_no": 0, "data": {"user_id": "1", "avatar_large": "a", "post_article_count": 3}}

        monkeypatch.setattr(JuejinClient, "_request", fake)
        info = JuejinClient(JuejinConfig(cookie="x")).get_user_info()
        assert captured["method"] == "GET"
        assert captured["data"] is None
        assert "/user_api/v1/user/get" in captured["url"]
        assert info.avatar_url == "a"
        assert info.article_count == 3


# ---------------------------------------------------------------- 字数参数（issue #4C）

class TestPublishWordCount:
    def test_publish_request_includes_word_counts(self):
        data = PublishArticleRequest(draft_id="d1", origin_word_count=15, encrypted_word_count=1077871).to_api_dict()
        assert data["origin_word_count"] == 15
        assert data["encrypted_word_count"] == 1077871

    def test_word_counts_omitted_when_none(self):
        data = PublishArticleRequest(draft_id="d1").to_api_dict()
        assert "origin_word_count" not in data
        assert "encrypted_word_count" not in data


# ---------------------------------------------------------------- 列表请求体

class TestListRequests:
    def test_list_drafts_request(self, client):
        client.list_drafts(ListDraftsRequest(page=2, page_size=5))
        assert client.calls[-1]["data"]["page_no"] == 2
        assert client.calls[-1]["data"]["page_size"] == 5

    def test_list_articles_request(self, client):
        client.list_articles(ListArticlesRequest(page=1, page_size=10, keyword="k", audit_status=None))
        assert client.calls[-1]["data"]["page_no"] == 1
        assert client.calls[-1]["data"]["keyword"] == "k"

    def test_list_drafts_parses_real_array(self, monkeypatch):
        c = make_client(monkeypatch, [{"err_no": 0, "data": [{"id": "1", "title": "t"}], "count": 1}])
        resp = c.list_drafts()
        assert resp.total == 1
        assert resp.drafts[0].title == "t"
