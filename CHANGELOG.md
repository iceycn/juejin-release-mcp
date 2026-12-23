# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-23

### Added
- 同时兼容 mcp Python SDK 1.x 与 2.x：1.x 继续走 `list_tools` / `call_tool` 装饰器，2.x 改走 `add_request_handler`
- 回归测试覆盖响应解析、客户端请求构造、MCP 工具分发；`pytest` 默认不再收集会打真实接口的脚本
- `scripts/verify_readonly.py`：用真实账号做只读冒烟验证

### Changed
- 草稿列表改为 `article_draft/list_by_user`
- 用户信息改为 `GET user_api/v1/user/get`
- 标签列表改为游标分页：`cursor` + `limit` + `sort_type` + `key_word`
- `article/detail` 请求携带字符串 `article_id` 与 `client_type=2608`
- 更新已发布文章走 `article/detail` → `article_draft/update` → `article/publish`
- `article_draft/delete` 请求体使用 `draft_id`
- 发布接口的 `origin_word_count` / `encrypted_word_count` 按实测作为可选参数；未传 `origin_word_count` 时用正文长度估算

### Fixed
- #1：全新安装会解析到 mcp 2.x，`Server.list_tools` 已移除，启动即崩
- #2：`update_draft` / `list_drafts` / `list_articles` / `list_tags` 越级相对导入；草稿列表、标签搜索、用户信息三个失效接口
- #3：列表类接口按 `data.data.*` 解析，真实 `data` 是数组，导致 `AttributeError`
- #4：`delete_draft` 误传 `id`、标签列表误传 `page_no`/`page_size`

### Security
- 从仓库移除硬编码掘金 Cookie 的 `tests/test_full_cookie.py`
- 取消跟踪 `.mcp.json` 与 `mcp-config.json`，避免本地凭据继续进入版本库
- 文档与 skill 示例不再包含真实 `sessionid`

## [0.1.1] - 2025-04-02

### Added
- MCP `initialize`：**instructions**（`mcp_instructions.py`），写入联调结论与使用约束
- `mcps/user-juejin/MCP_PROTOCOL.md`：TLS、Cookie、接口形态、测试结论
- `SERVER_METADATA.json` 扩展：`version`、`description`、`runtime` 条目

### Changed
- HTTP 客户端：`certifi` 不可用时回退系统默认 SSL 上下文
- `publish_article.json` 工具描述补充协议与联调说明
- `article_draft/create`、`article_draft/update`、`article/publish`、`article/list_by_user` 请求 URL 统一附加 `aid`、`uuid`（及列表接口 `spider=0`），与创作者中心一致
- `update_draft` 支持完整草稿字段及 `publishAfterUpdate`（更新后调用 `article/publish`）
- `PublishArticleRequest` 支持可选 `encrypted_word_count`、`origin_word_count`
- 请求头增加 `Origin`/`Referer`，可选 `JUEJIN_CSRF_TOKEN`（`x-secsdk-csrf-token`）
- `list_articles` 支持 `keyword`、`auditStatus`

### Fixed
- 部分环境 `SSL: CERTIFICATE_VERIFY_FAILED`：使用 certifi CA 路径（0.1.0 已引入依赖，本版文档与 instructions 对齐）

## [0.1.0] - 2025-04-02

### Added
- 首个发布版本
- 文章发布功能 (`publish_article`)
- 草稿管理功能 (`create_draft`, `update_draft`, `delete_draft`, `list_drafts`)
- 文章管理功能 (`get_article`, `list_articles`, `update_article`, `delete_article`)
- 分类标签功能 (`list_categories`, `list_tags`)
- 用户信息查询 (`get_user_info`)
- MCP stdio 模式支持
- PyPI 发布支持

### Security
- Cookie 通过环境变量注入，不落盘存储
