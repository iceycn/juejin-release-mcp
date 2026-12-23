"""回归测试：响应解析（issue #3）。

样本全部取自无凭据探测得到的真实响应结构（data 是数组、count 在顶层、
分类/标签名称在 item.category / item.tag、文章字段在 item.article_info）。
"""

import pytest

from user_juejin.models.response import (
    CreateDraftResponse,
    ListArticlesResponse,
    ListCategoriesResponse,
    ListDraftsResponse,
    ListTagsResponse,
    PublishArticleResponse,
    UserInfo,
)

# ---------------------------------------------------------------- 真实样本

CATEGORIES_RAW = {
    "err_no": 0,
    "err_msg": "success",
    "data": [
        {
            "category_id": "7717586684593831946",
            "category": {
                "category_id": "7717586684593831946",
                "category_name": "AI 编程",
                "category_url": "ai-coding",
            },
            "user_interact": {},
            "hot_tags": [],
        },
        {
            "category_id": "6809637769959178254",
            "category": {
                "category_id": "6809637769959178254",
                "category_name": "后端",
                "category_url": "backend",
            },
            "user_interact": {},
            "hot_tags": [],
        },
    ],
}

TAGS_RAW = {
    "err_no": 0,
    "err_msg": "success",
    "data": [
        {
            "tag_id": "6809640407484334093",
            "tag": {"tag_id": "6809640407484334093", "tag_name": "前端", "post_article_count": 729274},
            "user_interact": {},
        },
        {
            "tag_id": "6809640408797167623",
            "tag": {"tag_id": "6809640408797167623", "tag_name": "后端", "post_article_count": 12345},
            "user_interact": {},
        },
    ],
    "cursor": "2",
    "count": 725,
    "has_more": True,
}

DRAFTS_RAW = {
    "err_no": 0,
    "err_msg": "success",
    "data": [
        {
            "id": "7684439645418782747",
            "title": "草稿标题",
            "mark_content": "# 正文",
            "brief_content": "摘要",
            "category_id": "6809637769959178254",
            "tag_ids": ["6809640408797167623"],
            "ctime": "1789228587",
            "mtime": "1789269761",
            "status": 0,
        }
    ],
    "count": 1,
    "has_more": False,
}

ARTICLES_RAW = {
    "err_no": 0,
    "err_msg": "success",
    "data": [
        {
            "article_id": "7684439645419307035",
            "article_info": {
                "article_id": "7684439645419307035",
                "title": "Claude Code 配置 Playwright MCP 踩坑记",
                "brief_content": "摘要",
                "category_id": "7717586684593831946",
                "tag_ids": [7467857241178259507],
                "view_count": 178,
                "digg_count": 1,
                "comment_count": 0,
                "collect_count": 0,
                "ctime": "1789228587",
                "rtime": "1789269761",
                "status": 2,
                "audit_status": 2,
                "cover_image": "",
                "mark_content": "# 正文",
            },
            "author_user_info": {"user_id": "1462808802501902", "user_name": "莫依袄"},
            "category": {"category_id": "7717586684593831946", "category_name": "AI 编程"},
            "tags": [{"tag_id": "7467857241178259507", "tag_name": "MCP"}],
            "status": {"push_status": 0},
            "user_interact": {},
            "org": {},
            "req_id": "",
            "theme_list": [],
        }
    ],
    "count": 1,
    "has_more": False,
}

USER_RAW = {
    "err_no": 0,
    "err_msg": "success",
    "data": {
        "user_id": "1462808802501902",
        "user_name": "莫依袄",
        "company": "",
        "job_title": "",
        "avatar_large": "https://example.com/avatar.image",
        "level": 2,
        "power": 82,
        "followee_count": 0,
        "follower_count": 1,
        "post_article_count": 3,
        "digg_article_count": 4,
        "got_digg_count": 4,
        "got_view_count": 561,
        "can_tag_cnt": 0,
    },
}


# ---------------------------------------------------------------- 分类

class TestListCategoriesResponse:
    def test_real_array_shape(self):
        """data 是数组：不再抛 AttributeError，且取到真实分类名"""
        resp = ListCategoriesResponse.from_dict(CATEGORIES_RAW)
        assert resp.success is True
        assert len(resp.categories) == 2
        assert resp.categories[0].category_id == "7717586684593831946"
        assert resp.categories[0].category_name == "AI 编程"
        assert resp.categories[0].category_url == "ai-coding"
        assert resp.categories[1].category_name == "后端"

    def test_flat_item_still_supported(self):
        """兼容扁平结构（名称直接在元素顶层）"""
        raw = {"err_no": 0, "data": [{"category_id": "1", "category_name": "扁平", "category_url": "flat"}]}
        resp = ListCategoriesResponse.from_dict(raw)
        assert resp.categories[0].category_name == "扁平"

    def test_legacy_nested_dict_still_supported(self):
        """兼容旧的双层嵌套 data.data.categories"""
        raw = {"err_no": 0, "data": {"categories": [{"category_id": "1", "category_name": "旧结构"}]}}
        resp = ListCategoriesResponse.from_dict(raw)
        assert resp.categories[0].category_name == "旧结构"

    @pytest.mark.parametrize(
        "raw",
        [
            {"err_no": 0, "data": None},
            {"err_no": 0, "data": ""},
            {"err_no": 0},
            {"err_no": 0, "data": []},
            {"err_no": 2, "err_msg": "must login", "data": None},
        ],
    )
    def test_degenerate_payloads_do_not_raise(self, raw):
        resp = ListCategoriesResponse.from_dict(raw)
        assert resp.categories == []


# ---------------------------------------------------------------- 标签

class TestListTagsResponse:
    def test_real_array_shape(self):
        """data 是数组、count 在顶层、名称在 item.tag"""
        resp = ListTagsResponse.from_dict(TAGS_RAW)
        assert resp.success is True
        assert len(resp.tags) == 2
        assert resp.tags[0].tag_id == "6809640407484334093"
        assert resp.tags[0].tag_name == "前端"
        assert resp.tags[0].article_count == 729274
        assert resp.total == 725
        assert resp.has_more is True

    def test_flat_item_still_supported(self):
        raw = {"err_no": 0, "data": [{"tag_id": "1", "tag_name": "扁平", "article_count": 7}]}
        resp = ListTagsResponse.from_dict(raw)
        assert resp.tags[0].tag_name == "扁平"
        assert resp.tags[0].article_count == 7

    def test_legacy_nested_dict_still_supported(self):
        raw = {"err_no": 0, "data": {"tags": [{"tag_id": "1", "tag_name": "旧结构"}]}}
        resp = ListTagsResponse.from_dict(raw)
        assert resp.tags[0].tag_name == "旧结构"

    @pytest.mark.parametrize(
        "raw",
        [{"err_no": 0, "data": None}, {"err_no": 0, "data": ""}, {"err_no": 0}, {"err_no": 0, "data": []}],
    )
    def test_degenerate_payloads_do_not_raise(self, raw):
        assert ListTagsResponse.from_dict(raw).tags == []


# ---------------------------------------------------------------- 草稿

class TestListDraftsResponse:
    def test_real_array_shape(self):
        resp = ListDraftsResponse.from_dict(DRAFTS_RAW)
        assert resp.success is True
        assert resp.total == 1
        assert len(resp.drafts) == 1
        d = resp.drafts[0]
        assert d.id == "7684439645418782747"
        assert d.title == "草稿标题"
        assert d.brief_content == "摘要"
        assert d.category_id == "6809637769959178254"
        assert d.tag_ids == ["6809640408797167623"]
        assert d.ctime == "1789228587"

    def test_legacy_nested_dict_still_supported(self):
        raw = {
            "err_no": 0,
            "data": {"data": [{"id": "d1", "title": "旧草稿"}], "count": 1},
        }
        resp = ListDraftsResponse.from_dict(raw)
        assert resp.total == 1
        assert resp.drafts[0].id == "d1"

    @pytest.mark.parametrize(
        "raw",
        [{"err_no": 0, "data": None}, {"err_no": 0, "data": ""}, {"err_no": 0}, {"err_no": 0, "data": []}],
    )
    def test_degenerate_payloads_do_not_raise(self, raw):
        resp = ListDraftsResponse.from_dict(raw)
        assert resp.drafts == []
        assert resp.total == 0


# ---------------------------------------------------------------- 文章

class TestListArticlesResponse:
    def test_real_array_shape_reads_article_info(self):
        """字段在 item.article_info，顶层只有 article_id / status(dict)"""
        resp = ListArticlesResponse.from_dict(ARTICLES_RAW)
        assert resp.success is True
        assert resp.total == 1
        assert len(resp.articles) == 1
        a = resp.articles[0]
        assert a.article_id == "7684439645419307035"
        assert a.title == "Claude Code 配置 Playwright MCP 踩坑记"
        assert a.brief_content == "摘要"
        assert a.category_id == "7717586684593831946"
        assert a.view_count == 178
        assert a.digg_count == 1
        assert a.ctime == "1789228587"
        assert a.audit_status == 2
        assert a.status == 2  # 来自 article_info.status(int)，而非顶层 {"push_status": 0}
        assert [str(t) for t in a.tag_ids] == ["7467857241178259507"]

    def test_flat_item_still_supported(self):
        raw = {
            "err_no": 0,
            "data": [{"article_id": "1", "title": "扁平文章", "status": 1, "view_count": 5}],
            "count": 1,
        }
        resp = ListArticlesResponse.from_dict(raw)
        assert resp.articles[0].title == "扁平文章"
        assert resp.articles[0].status == 1
        assert resp.articles[0].view_count == 5

    def test_tag_ids_null_falls_back_to_tags(self):
        """article_info.tag_ids 可能为 null，回退到 item.tags[].tag_id"""
        raw = {
            "err_no": 0,
            "data": [
                {
                    "article_id": "1",
                    "article_info": {"article_id": "1", "title": "t", "tag_ids": None},
                    "tags": [{"tag_id": "100", "tag_name": "A"}, {"tag_id": "200", "tag_name": "B"}],
                }
            ],
        }
        resp = ListArticlesResponse.from_dict(raw)
        assert [str(t) for t in resp.articles[0].tag_ids] == ["100", "200"]

    def test_status_dict_at_top_level_is_ignored(self):
        """顶层 status 是 dict，不能被当成 int 写入"""
        raw = {"err_no": 0, "data": [{"article_id": "1", "status": {"push_status": 0}}]}
        resp = ListArticlesResponse.from_dict(raw)
        assert resp.articles[0].status == 0

    def test_legacy_nested_dict_still_supported(self):
        raw = {
            "err_no": 0,
            "data": {"data": [{"article_id": "1", "title": "旧文章"}], "count": 1, "has_more": True},
        }
        resp = ListArticlesResponse.from_dict(raw)
        assert resp.total == 1
        assert resp.has_more is True
        assert resp.articles[0].title == "旧文章"

    @pytest.mark.parametrize(
        "raw",
        [{"err_no": 0, "data": None}, {"err_no": 0, "data": ""}, {"err_no": 0}, {"err_no": 0, "data": []}],
    )
    def test_degenerate_payloads_do_not_raise(self, raw):
        resp = ListArticlesResponse.from_dict(raw)
        assert resp.articles == []
        assert resp.total == 0


# ---------------------------------------------------------------- 用户

class TestUserInfo:
    def test_real_field_names(self):
        """avatar_large / post_article_count / got_digg_count 正确映射"""
        resp = UserInfo.from_dict(USER_RAW)
        assert resp.user_id == "1462808802501902"
        assert resp.user_name == "莫依袄"
        assert resp.avatar_url == "https://example.com/avatar.image"
        assert resp.article_count == 3
        assert resp.digg_count == 4
        assert resp.follower_count == 1
        assert resp.level == 2
        assert resp.can_tag_cnt == 0
        assert resp.view_count == 561

    def test_legacy_field_names_still_supported(self):
        raw = {
            "err_no": 0,
            "data": {"user_id": "1", "avatar_url": "legacy", "article_count": 9, "digg_count": 8},
        }
        resp = UserInfo.from_dict(raw)
        assert resp.avatar_url == "legacy"
        assert resp.article_count == 9
        assert resp.digg_count == 8

    def test_real_name_wins_over_legacy(self):
        raw = {"err_no": 0, "data": {"avatar_large": "real", "avatar_url": "legacy"}}
        assert UserInfo.from_dict(raw).avatar_url == "real"

    @pytest.mark.parametrize(
        "raw",
        [{"err_no": 0, "data": None}, {"err_no": 0, "data": ""}, {"err_no": 0}, {"err_no": 2, "data": None}],
    )
    def test_degenerate_payloads_do_not_raise(self, raw):
        resp = UserInfo.from_dict(raw)
        assert resp.user_id == ""
        assert resp.article_count == 0


# ---------------------------------------------------------------- 草稿创建 / 发布

class TestCreateDraftResponse:
    def test_success(self):
        resp = CreateDraftResponse.from_dict({"err_no": 0, "data": {"id": "draft123", "article_id": ""}})
        assert resp.draft_id == "draft123"

    def test_data_none_does_not_raise(self):
        """旧实现 data=None 会抛 AttributeError；现在应安全返回空值"""
        resp = CreateDraftResponse.from_dict({"err_no": 1, "err_msg": "创建失败", "data": None})
        assert resp.success is False
        assert resp.draft_id == ""
        assert resp.err_msg == "创建失败"

    def test_data_missing_does_not_raise(self):
        resp = CreateDraftResponse.from_dict({"err_no": 2, "err_msg": "参数错误"})
        assert resp.draft_id == ""


class TestPublishArticleResponse:
    def test_success_builds_link(self):
        resp = PublishArticleResponse.from_dict({"err_no": 0, "data": {"article_id": "article123"}})
        assert resp.article_id == "article123"
        assert resp.link == "https://juejin.cn/post/article123"

    def test_data_none_does_not_raise(self):
        resp = PublishArticleResponse.from_dict({"err_no": 2, "err_msg": "参数错误", "data": None})
        assert resp.article_id == ""
        assert resp.link == ""
