#!/usr/bin/env python3
"""只读冒烟验证：用真实掘金账号验证客户端各接口的 URL / 参数名 / 响应解析是否正确。

**只调用只读接口**（用户信息、草稿列表、文章列表、分类、标签、文章详情），
不会创建、修改或删除任何内容。

用法：

    export JUEJIN_COOKIE="sessionid=xxx"   # Windows: $env:JUEJIN_COOKIE="sessionid=xxx"
    python scripts/verify_readonly.py [article_id]

未设置 `JUEJIN_COOKIE` 时直接退出。Cookie 只从环境变量读取，不落盘、不打印。
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from user_juejin.clients.juejin_client import JuejinClient  # noqa: E402
from user_juejin.models.request import ListArticlesRequest, ListDraftsRequest, ListTagsRequest  # noqa: E402


def _line(ok: bool, name: str, detail: str) -> bool:
    print(f"  {'✅' if ok else '❌'} {name}: {detail}")
    return ok


def main() -> int:
    if not os.getenv("JUEJIN_COOKIE"):
        print("请设置环境变量 JUEJIN_COOKIE", file=sys.stderr)
        return 2

    client = JuejinClient()
    results: list[bool] = []

    print("\n== 用户信息（user_api/v1/user/get，必须 GET）==")
    user = client.get_user_info()
    results.append(_line(
        user.success,
        "get_user_info",
        f"err_no={user.err_no} user_name={user.user_name!r} level={user.level} "
        f"article_count={user.article_count} view_count={user.view_count}",
    ))

    print("\n== 草稿列表（article_draft/list_by_user）==")
    drafts = client.list_drafts(ListDraftsRequest(page=1, page_size=5))
    results.append(_line(
        drafts.success,
        "list_drafts",
        f"err_no={drafts.err_no} total={drafts.total} 本页={len(drafts.drafts)} "
        f"首个标题={(drafts.drafts[0].title if drafts.drafts else '')[:24]!r}",
    ))

    print("\n== 文章列表（article/list_by_user）==")
    articles = client.list_articles(ListArticlesRequest(page=1, page_size=5))
    results.append(_line(
        articles.success and len(articles.articles) > 0,
        "list_articles",
        f"err_no={articles.err_no} total={articles.total} 本页={len(articles.articles)} "
        f"首个标题={(articles.articles[0].title if articles.articles else '')[:24]!r}",
    ))

    print("\n== 分类列表（tag_api/v1/query_category_list）==")
    cats = client.list_categories()
    named = [c for c in cats.categories if c.category_name]
    results.append(_line(
        cats.success and len(named) > 0,
        "list_categories",
        f"err_no={cats.err_no} 解析出名称的分类={len(named)} "
        f"示例={[(c.category_id, c.category_name) for c in named[:3]]}",
    ))

    print("\n== 标签列表（query_tag_list，游标分页：page→cursor）==")
    page1 = client.list_tags(ListTagsRequest(page=1, page_size=5))
    page2 = client.list_tags(ListTagsRequest(page=2, page_size=5))
    ids1 = [t.tag_id for t in page1.tags]
    ids2 = [t.tag_id for t in page2.tags]
    paged = bool(ids1) and bool(ids2) and not set(ids1) & set(ids2)
    results.append(_line(
        page1.success and page2.success and paged,
        "list_tags",
        f"第1页={[t.tag_name for t in page1.tags][:5]} 第2页={[t.tag_name for t in page2.tags][:5]} "
        f"两页不重叠={paged} next_cursor={page2.next_cursor!r}",
    ))

    article_id = sys.argv[1] if len(sys.argv) > 1 else (
        articles.articles[0].article_id if articles.articles else ""
    )
    if article_id:
        print(f"\n== 文章详情（article/detail，必须带 client_type）==")
        detail = client.get_article(article_id)
        results.append(_line(
            bool(detail.get("success")) and bool(detail.get("draft_id")),
            "get_article",
            f"article_id={detail.get('article_id')} draft_id={detail.get('draft_id')!r} "
            f"title={(detail.get('title') or '')[:24]!r} 正文长度={len(detail.get('mark_content') or '')} "
            f"error={detail.get('error')}",
        ))
    else:
        print("\n== 文章详情 ==\n  ⏭️  跳过：账号下没有已发布文章")

    passed = sum(1 for r in results if r)
    print(f"\n总计: {passed}/{len(results)} 项通过")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
