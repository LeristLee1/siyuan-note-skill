# siyuan-note-skill

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![SiYuan](https://img.shields.io/badge/SiYuan-3.8.x-3b82f6)](https://b3log.org/siyuan/)
[![Agent Skill](https://img.shields.io/badge/Agent-Skill-8b5cf6)](SKILL.md)

一个 **Hermes / generic AI agent skill**：通过思源笔记（SiYuan Note）内核的 HTTP REST API 直接读写笔记，
**不需要 MCP、不需要额外 CLI、不需要浏览器**，只要内核在跑（本地或远程）就能用。

> 适用于 Claude Code / Codex / OpenCode / Hermes Agent 等能执行 shell + 读 skill 文件的 agent。
> 如果你更喜欢 MCP server 或 CLI，见文末「相关项目」。

## 与其他方案的区别

- **纯 HTTP API**：所有操作都是 `curl`/Python 调 `/api/...`，零依赖、无版本锁定。
- **实测踩坑清单**：`deleteBlock` vs `removeBlock`、`insertBlock`/`appendBlock` 的位置与 parentID 行为、
  块类型不匹配会被静默吞掉、SQL 只能 LIKE 搜索、`removeDoc` 要传全 `notebook`+`id`+`path`、
  `conf.json` 的 `token` 与 `--accessAuthCode` 的区别等。
- **自托管全流程**：SiYuan-Kernel 的 systemd 安装 / 升级 / 回滚 / 文件集合验证。
- **退路**：内核没跑或 token 未知时，直接从磁盘读 `.sy` 文件内容。
- **附件与脱敏**：`.mht` → 自包含 HTML；分享/发布时的姓名全量掩码与顺序陷阱。
- **安全核对**：远程实例暴露面判断、CVE 命中对照、给第二个 agent 接入时的最小权限规矩。

## 目录

```
SKILL.md                    主文件（agent 读这个）
references/mht-extraction.md MHT 页面解析（编码判定等）
scripts/mht2html.py          MHT → 单文件 HTML（cid: 内嵌 data URI）
templates/siyuan.service    自托管内核的 systemd unit 模板
```

## 快速开始

1. 把整个目录放到你的 agent 技能目录，例如 Hermes：

   ```bash
   cp -r siyuan-note-skill ~/.hermes/skills/note-taking/siyuan-note
   ```

2. 填入你自己的两个值（**本仓库内的值已脱敏为占位符**）：

   ```bash
   cd ~/.hermes/skills/note-taking/siyuan-note
   sed -i 's/{{SIYUAN_TOKEN}}/<你的 API token>/g; s/{{NOTEBOOK_ID}}/<你的默认笔记本 ID>/g' SKILL.md
   grep -c '{{' SKILL.md    # 返回 0 才算填完
   ```

   取 token / 笔记本 ID 的命令也写在 SKILL.md「首次使用先取两个值」里：

   ```bash
   # token（内核 conf.json）
   python3 -c "import json;print(json.load(open('/var/lib/siyuan/workspace/conf/conf.json'))['token'])"
   # 笔记本列表
   curl -s -X POST http://127.0.0.1:6806/api/notebook/lsNotebooks \
     -H "Authorization: Token $SIYUAN_TOKEN" -H 'Content-Type: application/json' -d '{}'
   ```

3. 让 agent 读 `SKILL.md`，开始建/查/改笔记。也可以只把 `SIYUAN_TOKEN`、`SIYUAN_NOTEBOOK_ID`
   设为环境变量，按 SKILL.md 中的「Token 自动发现」走。

## 安全提醒

- **API token 等于「能删光全部笔记」的权限**。不要提交进仓库、不要发给别人；本仓库已不含任何真实值。
- 内核默认只监听 `127.0.0.1:6806`。若把 `/api` 反代到公网：先看 SKILL.md 里「远程实例：先确认暴露面」，
  给第二个 agent 接入时**不要交出原 token**，改用带动作白名单/限流/审计的受限代理。
- 内核升级前先备份工作区；升级后按 SKILL.md 的「升级后必须验证的不是文档数，是文件集合」检查。

## 兼容性

- 思源笔记内核 **3.8.x** 实测（3.8.2 / 3.8.9，Linux；2026-11）。
- 其他版本 API 行为可能有差异，`SiYuan-Kernel serve --help` 与 `/api/system/version` 先确认。

## 相关项目

不是唯一解，按习惯选：

- 官方 `siyuan-note/siyuan-openai-plugin`：让 ChatGPT/Codex 访问本地工作区的官方插件（含 skill）
- `yangtaihong59/siyuan-plugins-mcp-sisyphus`：MCP server + CLI + Skills，权限细粒度
- `dazexcl/siyuan-skill`：思源笔记 AI agent 调度 skill
- `frostime/siyuan-cli`：Agent-First CLI（`siyuan-cli skill install`）
- 其它 MCP server：`xgq18237/siyuan_mcp_server`、`Fromsko/siyuan-mcp-server` 等

## 许可

MIT（见 `LICENSE`）。基于 Hermes Agent 的 `siyuan-note` 技能整理脱敏而来。
