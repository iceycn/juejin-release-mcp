---
name: juejin-mcp
description: Use when publishing, drafting, listing, updating, or deleting Juejin articles through the juejin-release-mcp server, or when diagnosing JUEJIN_COOKIE, mcp 2.x startup, empty list tools, or Juejin API parameter errors.
---

# 掘金 MCP

通过 `juejin-release-mcp` 管理掘金文章。需要环境变量 `JUEJIN_COOKIE`，格式 `sessionid=...`。Cookie 只放在 MCP 配置或本机环境变量中，不要写进仓库、issue 或对话记录。

## 配置

```json
{
  "mcpServers": {
    "juejin": {
      "command": "uvx",
      "args": ["juejin-release-mcp"],
      "env": {
        "JUEJIN_COOKIE": "sessionid=your_sessionid"
      }
    }
  }
}
```

可选：`JUEJIN_AID`（默认 2608）、`JUEJIN_UUID`、`JUEJIN_CSRF_TOKEN`、`JUEJIN_TIMEOUT`。

先调用 `get_user_info` 确认登录态，再做写操作。

## 工具

| 工具 | 作用 | 必填 |
|------|------|------|
| `publish_article` | 创建草稿并发布 | `title`, `content` |
| `create_draft` | 只创建草稿 | `title`, `content` |
| `update_draft` | 更新草稿；`publishAfterUpdate=true` 时接着发布 | `draftId` |
| `delete_draft` | 删除草稿 | `draftId` |
| `list_drafts` | 草稿列表 | - |
| `get_article` | 文章详情，含 `draft_id` 与正文 | `articleId` |
| `list_articles` | 已发布文章列表 | - |
| `update_article` | 更新已发布文章 | `articleId` |
| `delete_article` | 删除已发布文章 | `articleId` |
| `list_categories` | 分类 | - |
| `list_tags` | 标签，可按 `keyword` 搜索 | - |
| `get_user_info` | 当前用户 | - |

参数名使用 camelCase：`draftId`、`articleId`、`categoryId`、`tagIds`、`pageSize`。

## 操作约定

1. 发文前用 `list_categories` / `list_tags` 取真实 ID，不要猜。
2. `publish_article` 内部顺序是创建草稿再发布。字数参数可选；未传时服务端用正文长度估算 `origin_word_count`。
3. 掘金没有 `article/update`。`update_article` 会先取详情中的 `draft_id`，再更新草稿并重新发布。
4. 删除草稿、删除文章都不可恢复，执行前复述目标 ID 和标题。
5. 列表为空时先看 `success` / `error`，不要把解析失败当成“没有内容”。

## 常见错误

| 现象 | 处理 |
|------|------|
| 启动即崩，`Server` 没有 `list_tools` | 升级到 `juejin-release-mcp>=0.2.0`，该版本兼容 mcp 1.x 与 2.x |
| `JUEJIN_COOKIE` 未设置 | 在 MCP `env` 中配置 |
| 鉴权失败 / 空列表 | Cookie 过期，重新从浏览器复制 `sessionid` |
| `请求路由不存在` | 确认使用的是 0.2.0；草稿列表、用户信息、文章更新在旧版会打到失效地址 |
| `err_no=2` 参数错误 | 核对应工具必填参数；删除草稿必须走 `draftId` |
| `err_no=1012` 账户受到限制 | 掘金侧限制了该账号发文，先在创作者中心处理账号状态 |

## 更多

- 参数与返回值：[reference.md](reference.md)
- 对话示例：[examples.md](examples.md)
- 源码与发版：https://github.com/iceycn/juejin-release-mcp
