"""回归测试：MCP 服务器（issue #1 兼容性、issue #2A 相对导入）。

这些测试同时在 mcp 1.x 与 mcp 2.x 下运行（发版前双环境验证）。
"""

import asyncio
import json

import pytest

from user_juejin import server as server_mod
from user_juejin.clients.juejin_client import JuejinClient
from user_juejin.config import JuejinConfig

EXPECTED_TOOLS = {
    "publish_article",
    "create_draft",
    "update_draft",
    "delete_draft",
    "list_drafts",
    "get_article",
    "list_articles",
    "update_article",
    "delete_article",
    "list_categories",
    "list_tags",
    "get_user_info",
}


@pytest.fixture()
def wired(monkeypatch):
    """把工具调用接到假的 HTTP 层，避免任何网络请求。"""
    calls = []

    def fake_request(self, url, data=None, method="POST"):
        calls.append({"url": url, "data": data, "method": method})
        if "/article/detail" in url:
            return {
                "err_no": 0,
                "data": {
                    "article_id": "A1",
                    "article_info": {"article_id": "A1", "draft_id": "D1", "title": "T", "mark_content": "body"},
                },
            }
        if "/article_draft/list_by_user" in url:
            return {"err_no": 0, "data": [{"id": "D1", "title": "草稿"}], "count": 1}
        if "/article/list_by_user" in url:
            return {
                "err_no": 0,
                "data": [{"article_id": "A1", "article_info": {"article_id": "A1", "title": "文章"}}],
                "count": 1,
            }
        if "/query_category_list" in url:
            return {"err_no": 0, "data": [{"category_id": "C1", "category": {"category_name": "后端"}}]}
        if "/query_tag_list" in url:
            return {
                "err_no": 0,
                "data": [{"tag_id": "T1", "tag": {"tag_name": "MCP", "post_article_count": 5}}],
                "count": 1,
                "has_more": False,
            }
        if "/user/get" in url:
            return {"err_no": 0, "data": {"user_id": "U1", "user_name": "u", "avatar_large": "a",
                                          "post_article_count": 3, "got_digg_count": 4}}
        return {"err_no": 0, "err_msg": "success", "data": {}}

    monkeypatch.setattr(JuejinClient, "_request", fake_request)
    client = JuejinClient(JuejinConfig(cookie="sessionid=fake"))
    monkeypatch.setattr(server_mod, "_client", client)
    monkeypatch.setattr(server_mod, "_article_service", server_mod.ArticleService(client))
    return calls


def call_tool(name, arguments=None):
    """兼容两代 SDK 的工具调用入口。"""
    result = asyncio.run(server_mod.dispatch_tool(name, arguments or {}))
    return json.loads(result[0].text)


# ---------------------------------------------------------------- 导入与注册（issue #1）

class TestImportAndRegistration:
    def test_module_imports(self):
        """mcp 2.x 下 import 不再抛 AttributeError"""
        assert hasattr(server_mod, "server")
        assert hasattr(server_mod, "main")

    def test_all_tools_registered(self):
        tools = asyncio.run(server_mod.list_tool_definitions())
        assert {t.name for t in tools} == EXPECTED_TOOLS

    def test_tool_count(self):
        assert len(asyncio.run(server_mod.list_tool_definitions())) == 12

    def test_every_tool_has_input_schema(self):
        for tool in asyncio.run(server_mod.list_tool_definitions()):
            # mcp 1.x 用 inputSchema 属性；mcp 2.x 改成 input_schema（alias 仍是 inputSchema）
            schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None)
            assert schema is not None, tool.name
            assert schema["type"] == "object"
            assert isinstance(tool.description, str) and tool.description


# ---------------------------------------------------------------- 相对导入（issue #2A）

class TestNoBeyondTopLevelImport:
    @pytest.mark.parametrize(
        "tool,args",
        [
            ("update_draft", {"draftId": "D1", "title": "t"}),
            ("list_drafts", {}),
            ("list_articles", {}),
            ("list_tags", {}),
        ],
    )
    def test_tool_does_not_raise_import_error(self, wired, tool, args):
        result = call_tool(tool, args)
        assert "relative import" not in json.dumps(result, ensure_ascii=False)
        assert result.get("success") is not False, result


# ---------------------------------------------------------------- 各工具行为

class TestListTools:
    def test_list_drafts(self, wired):
        result = call_tool("list_drafts")
        assert result["success"] is True
        assert result["total"] == 1
        assert result["drafts"][0]["title"] == "草稿"

    def test_list_articles(self, wired):
        result = call_tool("list_articles")
        assert result["success"] is True
        assert result["articles"][0]["title"] == "文章"

    def test_list_categories(self, wired):
        result = call_tool("list_categories")
        assert result["success"] is True
        assert result["categories"][0]["name"] == "后端"

    def test_list_tags(self, wired):
        result = call_tool("list_tags")
        assert result["success"] is True
        assert result["tags"][0]["name"] == "MCP"
        assert result["tags"][0]["article_count"] == 5
        assert result["total"] == 1

    def test_list_tags_uses_cursor(self, wired):
        call_tool("list_tags", {"page": 2, "pageSize": 10})
        tag_call = next(c for c in wired if "/query_tag_list" in c["url"])
        assert tag_call["data"]["cursor"] == "10"
        assert tag_call["data"]["limit"] == 10

    def test_get_user_info(self, wired):
        result = call_tool("get_user_info")
        assert result["success"] is True
        assert result["user_id"] == "U1"
        assert result["avatar_url"] == "a"
        assert result["article_count"] == 3
        assert result["digg_count"] == 4

    def test_get_user_info_uses_get(self, wired):
        call_tool("get_user_info")
        user_call = next(c for c in wired if "/user/get" in c["url"])
        assert user_call["method"] == "GET"


class TestDraftTools:
    def test_update_draft(self, wired):
        result = call_tool("update_draft", {"draftId": "D1", "title": "新标题"})
        assert result["success"] is True
        update_call = next(c for c in wired if "/article_draft/update" in c["url"])
        assert update_call["data"]["id"] == "D1"

    def test_update_draft_publish_after_update(self, wired):
        result = call_tool("update_draft", {"draftId": "D1", "content": "12345", "publishAfterUpdate": True})
        assert result["success"] is True
        assert result["publish"]["success"] is True
        pub_call = next(c for c in wired if "/article/publish" in c["url"])
        assert pub_call["data"]["draft_id"] == "D1"
        assert pub_call["data"]["origin_word_count"] == 5

    def test_delete_draft_uses_draft_id(self, wired):
        result = call_tool("delete_draft", {"draftId": "D1"})
        assert result["success"] is True
        del_call = next(c for c in wired if "/article_draft/delete" in c["url"])
        assert del_call["data"] == {"draft_id": "D1"}

    def test_create_draft(self, wired):
        result = call_tool("create_draft", {"title": "t", "content": "c"})
        assert result["success"] is True


class TestArticleTools:
    def test_get_article_sends_client_type(self, wired):
        call_tool("get_article", {"articleId": "A1"})
        detail_call = next(c for c in wired if "/article/detail" in c["url"])
        assert detail_call["data"]["client_type"] == 2608
        assert isinstance(detail_call["data"]["article_id"], str)

    def test_update_article(self, wired):
        result = call_tool("update_article", {"articleId": "A1", "title": "新标题"})
        assert result["success"] is True
        urls = [c["url"] for c in wired]
        assert any("/article_draft/update" in u for u in urls)
        assert any("/article/publish" in u for u in urls)
        assert not any("/article/update" in u for u in urls)

    def test_delete_article(self, wired):
        result = call_tool("delete_article", {"articleId": "A1"})
        assert result["success"] is True


class TestPublishTool:
    def test_publish_article_sends_word_count(self, wired):
        result = call_tool("publish_article", {"title": "t", "content": "12345"})
        assert result["success"] is True
        pub_call = next(c for c in wired if "/article/publish" in c["url"])
        assert pub_call["data"]["origin_word_count"] == 5

    def test_publish_article_explicit_word_count(self, wired):
        call_tool("publish_article", {"title": "t", "content": "12345", "originWordCount": 99})
        pub_call = next(c for c in wired if "/article/publish" in c["url"])
        assert pub_call["data"]["origin_word_count"] == 99

    def test_publish_article_encrypted_word_count_optional(self, wired):
        call_tool("publish_article", {"title": "t", "content": "x", "encryptedWordCount": 1077871})
        pub_call = next(c for c in wired if "/article/publish" in c["url"])
        assert pub_call["data"]["encrypted_word_count"] == 1077871


class TestErrorHandling:
    def test_unknown_tool(self, wired):
        result = call_tool("nonexistent_tool")
        assert result["success"] is False

    def test_missing_required_argument(self, wired):
        result = call_tool("update_draft", {})
        assert result["success"] is False
        assert "draftId" in result["error"]

    def test_tool_exception_is_captured(self, wired, monkeypatch):
        def boom(self, url, data=None, method="POST"):
            raise RuntimeError("模拟网络故障")

        monkeypatch.setattr(JuejinClient, "_request", boom)
        result = call_tool("list_drafts")
        assert result["success"] is False
        assert "模拟网络故障" in result["error"]