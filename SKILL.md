---
name: siyuan-note
description: Manage notebooks, documents, and markdown via SiYuan API.
version: 0.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [siyuan, note-taking, markdown, rest-api, knowledge-base]
---

# SiYuan Note Skill

Interact with a local or remote SiYuan Note (思源笔记) kernel via its HTTP REST API to create, query, and update documents and blocks.

## When to Use

- Save AI-generated content, research reports, or analysis into SiYuan Note.
- Query existing notebooks, documents, or block content in SiYuan.
- Create new Markdown documents or append blocks in SiYuan Note.

Don't use for:
- Plain local Markdown file operations where SiYuan is not running (use `write_file`/`read_file` directly).

## Prerequisites

- SiYuan Note Kernel running locally or remotely (default port: `6806`).

### 本机实例（把占位符换成自己的值）

| 项 | 值 |
|---|---|
| 内核地址 | `http://127.0.0.1:6806` |
| **API Token** | `{{SIYUAN_TOKEN}}` |
| 工作区 | `/var/lib/siyuan/workspace` |
| 默认笔记本 ID | `{{NOTEBOOK_ID}}`（换成你自己的笔记本 ID） |
| 内核版本 | 3.8.9（2026-11-07 从 3.8.2 升级，修 CVE-2026-101092 等 3.8.4 前漏洞） |
| 鉴权头 | `Authorization: Token {{SIYUAN_TOKEN}}` |

> **首次使用先取两个值**：
>
> - token：`python3 -c "import json;print(json.load(open('/var/lib/siyuan/workspace/conf/conf.json'))['token'])"`（或 `export SIYUAN_TOKEN=...`）
> - 笔记本 ID：`curl -s -X POST http://127.0.0.1:6806/api/notebook/lsNotebooks -H "Authorization: Token $SIYUAN_TOKEN" -H 'Content-Type: application/json' -d '{}'`
>
> 把本文件与命令里的 `{{SIYUAN_TOKEN}}` / `{{NOTEBOOK_ID}}` 替换成自己的值即可。

> **版本备注（2026-11-07 已在 3.8.9 实测）**：`insertBlock`+`previousID` 中段插入**已修复可用**；
> `removeDoc` 改为必须传全 `notebook`+`id`+`path`。其余“内核 3.8.2 实测”结论未逐条复测。

填好 token 后可直接调用：

```bash
curl -s -X POST http://127.0.0.1:6806/api/notebook/lsNotebooks \
  -H "Authorization: Token {{SIYUAN_TOKEN}}" \
  -H 'Content-Type: application/json' -d '{}'
```

> ⚠️ **Token ≠ 登录密码**。内核启动参数里的 `--accessAuthCode=` 是 Web 界面登录密码，
> **不能**用作 API token（会返回 401）。API token 是内核生成并写入
> `/var/lib/siyuan/workspace/conf/conf.json` 的 `token` 字段。
>
> 用 accessAuthCode 打 API 会先后拿到 `Auth failed [header: Authorization]` 和
> `Auth failed [session]`；想拿它换会话的 `/api/system/loginAccessAuth` 端点**不存在（404）**。
> **见到 401 不要去调鉴权**：直接读 `conf.json` 的 `token`；连 token 也拿不到，就跳到
> 下文「读笔记的磁盘直读法」——`grep -rl` 命中 `.sy` 再解析，比排查鉴权快得多。

### Token 自动发现（换机器时用）

```python
import json, os

conf_path = "/var/lib/siyuan/workspace/conf/conf.json"
token = os.environ.get("SIYUAN_TOKEN")
if not token and os.path.exists(conf_path):
    with open(conf_path) as f:
        token = json.load(f).get("token")
```

若 `conf.json` 无 `token` 字段（实测遇到过 `conf.get("token")` 返回 `None` 的情况——带着它请求会直接 401），
先用 `SIYUAN_TOKEN` 环境变量（或上面「首次使用先取两个值」里的命令取 token）即可，不必先去翻内核启动参数；
都拿不到再 `ps -eo args | grep SiYuan-Kernel`，注意区分 `--accessAuthCode`（登录密码，非 API token）。

## 远程实例：先确认暴露面（要给第二个 agent 接入时必做）

本机内核跑在 `127.0.0.1:6806` 和把它挂到一个公网域名，安全等级完全不同。同一个思源常有两
条对外通道，能力天差地别，**不要混为一谈**：

| 通道 | 典型形态 | 能力 |
|---|---|---|
| 内核 API | 域名直接反代到 `6806` | **全权限**：建/改/删文档、传附件、跑 SQL |
| 发布/分享插件 | 第三方 share 插件、内置发布服务 | 只读（受发布角色限制） |

判断某个域名是哪一条，两次请求就够：

```bash
# 1) 版本端点不需要鉴权——能返回就说明内核直接挂在公网上
curl -s https://<host>/api/system/version      # → {"code":0,"data":"3.8.2"}

# 2) 带 token 打读接口：能列出笔记本 = 该域名握有完整读写权
curl -s -X POST https://<host>/api/notebook/lsNotebooks \
  -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{}'
```

第 1 条通、第 2 条带 token 能读出内容，含义是：**这个 token 的持有者可以删光用户全部笔记**。
跟用户沟通时要说这一句，而不是笼统地说“公网暴露有风险”。

**不要只看 `conf.json` 的 `token` 字段判断“有没有 token”——字段为空而 API 仍然要求鉴权是可能的
（实测返回 `{"code":-1,"msg":"Auth failed [session]"}`）。以一次真实请求的结果为准。**

### 版本安全核对：结论要带命中清单，不要只喊危险

```bash
curl -s https://api.github.com/repos/siyuan-note/siyuan/releases/latest \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['tag_name'])"
```

拿到本机版本和最新版本后，逐个比对公开 CVE 的**影响版本区间**，给一张三列表（CVE / 影响版本 /
本机是否命中），只报命中的那几条并写明危害等级与利用前提（是否需要启用发布服务、是否需要只读账号）。

**没命中高危就不要说“危险”。** 准确的说法是“版本落后”，然后把升级作为唯一动作建议——
升级十分钟，改造架构是另一回事。用户说“token 从没外传、界面也有密码”时这个判断是对的：
真实风险不是被猜到，而是**永久留在扫描器名单上，将来任何 0day 先打到它**。

### 接给第二个 agent 时的硬规矩

- **不要交出内核 token。** 用受限代理（动作白名单 + 限流 + 审计），token 只存在代理里；
  对方拿代理凭证，删不了东西。
- token 常常明文躺在配置文件或 skill 文件里（本就是其设计），交接前先想清楚它会流向哪里。

### 把本技能打包给另一台机器：必须脱敏

技能文件里硬编码着 token 和笔记本 ID。直接拷过去，等于把「删光全部笔记」的权限交出去——
目标实例即使是同一台机器上的本地实例，token 也必然不同。

步骤：

1. 复制技能目录到临时目录（**不要就地改**，本机还要用）；
2. 全文替换两个值：token → `{{SIYUAN_TOKEN}}`，笔记本 ID → `{{NOTEBOOK_ID}}`；
3. 把「已配置，直接用」这类措辞改成「首次使用先填 token」；
4. 在配置表前插入取 token / 取笔记本 ID 的命令，让对方自己填；
5. 附一份安装说明，写清解压位置与替换命令；
6. **打包后解压回读**，`grep` 确认真实值出现次数为 0。

```bash
sed -i 's/{{SIYUAN_TOKEN}}/你的token/g; s/{{NOTEBOOK_ID}}/你的笔记本ID/g' SKILL.md
grep -c '{{' SKILL.md    # 返回 0 才算填完
```

判据：**包里只要还能搜到真实 token，就不算可交付。** 验证要在解压后的副本上做，不要只信打包前的内存对象。

同一个仓里的其他文件（`references/`、`scripts/`）也要扫一遍——token 不只存在于 SKILL.md。

## 首次安装（全新机器 / 裸 VPS）

内核 `serve` 的可用参数决定了 unit 怎么写——**没有 `--host`**，默认就绑 `127.0.0.1`。
先跑一次 `SiYuan-Kernel serve --help` 看当前版本支持什么，不要照抄别的机器上的旧 unit。

```bash
useradd -r -m -s /usr/sbin/nologin siyuan
mkdir -p /var/lib/siyuan/workspace /opt/siyuan
tar xzf siyuan-<VER>-linux.tar.gz -C /tmp
mv /tmp/siyuan-<VER>-linux /opt/siyuan
chown -R siyuan:siyuan /opt/siyuan /var/lib/siyuan
chmod +x /opt/siyuan/resources/kernel/SiYuan-Kernel
```

单元 `/etc/systemd/system/siyuan.service`：

```ini
[Unit]
Description=SiYuan Note Server
After=network.target

[Service]
Type=simple
User=siyuan
Group=siyuan
WorkingDirectory=/opt/siyuan/resources
ExecStart=/opt/siyuan/resources/kernel/SiYuan-Kernel serve --workspace=/var/lib/siyuan/workspace --wd=/opt/siyuan/resources --port=6806 --lang=zh-CN --accessAuthCode=<随机16位>
Restart=on-failure
RestartSec=5
LimitNOFILE=65535

[Install]
WantedBy=multi-user.target
```

- `LimitNOFILE=65535` 必须写，默认 1024 在笔记多时爆 `too many open files`。
- 用非 root 用户跑；`--accessAuthCode` 是网页登录密码，不是 API token。
- 加 `--host` 会让内核打印帮助并 **exit 1**，systemd 报 `status=1/FAILURE`。
- 验证：`curl -s http://127.0.0.1:6806/api/system/version` → `{"code":0,"data":"<版本>"}`。
- 对外暴露交给 cloudflared / nginx，内核只监听回环。

### 国内机器下载安装包：官方 CDN 优先，镜像可能拼出坏文件

| 源 | 实测 |
|---|---|
| `https://release.b3log.org/siyuan/siyuan-<VER>-linux.tar.gz` | 官方 CDN，国内可达，常只有 ~100 KB/s |
| GitHub 直连 | 国内约 44 KB/s，264MB 要一个半小时 |
| gh-proxy 类镜像 | 单连接分段能到 800 KB/s，但**多线程拼接会产出坏文件** |

**验收只认 sha256**：先在能高速访问 GitHub 的机器上下载一份并算出 `sha256sum` 作为基准，
目标机下完必须比对这个值——只比文件大小会放过坏包。

**不要在下载还在写文件时算哈希**：aria2 会预分配文件长度，`stat` 显示已到 100% 时内容可能还没写完，
此时 `sha256sum` 必然不符、`gzip -t` 报损坏，很容易误判成「镜像给的数据是坏的」而推倒重来。
等进程返回 `EXIT=0` 再校验。

## 升级内核（版本更新）

内核是 `/opt/siyuan/resources/kernel/SiYuan-Kernel` 加 systemd 单元，升级就是二进制目录整体替换；
**笔记数据在 `/var/lib/siyuan/workspace`，不在安装目录里**，但升级前仍必须先备份工作区（新版本会迁移数据结构，回退不保证）。

```bash
# 1. 备份工作区 + 单元文件
B=$HOME/backups/siyuan-$(date +%Y%m%d); mkdir -p $B
tar czf $B/workspace.tar.gz -C /var/lib/siyuan workspace
cp /etc/systemd/system/siyuan.service $B/

# 2. 下载新版本（先查最新 tag，再拼 release URL）
curl -s https://api.github.com/repos/siyuan-note/siyuan/releases/latest \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['tag_name'])"
curl -L -o /tmp/siyuan.tar.gz \
  https://github.com/siyuan-note/siyuan/releases/download/v<VER>/siyuan-<VER>-linux.tar.gz
tar xzf /tmp/siyuan.tar.gz -C /tmp && find /tmp -name SiYuan-Kernel -path '*kernel*'

# 3. 关键：换上去之前先问新二进制自己的版本
/tmp/siyuan-<VER>-linux/resources/kernel/SiYuan-Kernel --version

# 4. 停服 → 旧目录改名（保留回滚）→ 部署 → 改属主 → 启动
systemctl stop siyuan
mv /opt/siyuan /opt/siyuan.bak-<OLDVER>
cp -a /tmp/siyuan-<VER>-linux /opt/siyuan
chown -R siyuan:siyuan /opt/siyuan
systemctl start siyuan && sleep 10 && systemctl is-active siyuan
```

### 升级后必须验证的不是“文档数”，是文件集合

`find ... -name '*.sy' | wc -l` 会把 `history/`（历史快照）和 `data/.trash/` 一起数进来，数字远大于真实篇数，
一眼看上去像“丢了 30 篇”。正确做法是比对**文件集合**，并先把备份列表里的 `workspace/` 前缀归一化：

```bash
tar tzf $B/workspace.tar.gz | grep '\.sy$' | grep '^workspace/data/' | grep -v '/\.trash/' \
  | sed 's|^workspace/||' | sort > /tmp/old.txt
find /var/lib/siyuan/workspace/data -name '*.sy' -not -path '*/.trash/*' \
  | sed 's|^/var/lib/siyuan/workspace/||' | sort > /tmp/new.txt
diff /tmp/old.txt /tmp/new.txt && echo '✓ 文档集合一致'
```

再补三项：`/api/system/version` 返回新版本、`/api/notebook/lsNotebooks` 列出原笔记本、
取一篇长文档 `getBlockKramdown` 抽查关键字符串仍在（字符数 + 几个业务关键词）。
`journalctl -u siyuan --since '2 min ago' | grep -iE 'error|panic|fail'` 为空才算完。

回滚：`systemctl stop siyuan && mv /opt/siyuan /opt/siyuan.broken && mv /opt/siyuan.bak-<OLDVER> /opt/siyuan && systemctl start siyuan`。
旧目录和安装包加起来通常 1GB 上下，先留几天再清。

## Core API Specification

### Authentication
- **Header**: `Authorization: Token <API_TOKEN>` (Note: `Token` is capitalized).
- **Content-Type**: `application/json`.

### Canonical API Endpoints

1. **List Notebooks**: `POST http://127.0.0.1:6806/api/notebook/lsNotebooks`
   - Body: `{}`
   - Returns notebook ID, name, status.

2. **Create Document with Markdown**: `POST http://127.0.0.1:6806/api/filetree/createDocWithMd`
   - Body:
     ```json
     {
       "notebook": "<NOTEBOOK_ID>",
       "path": "/文档标题或路径",
       "markdown": "# 标题\n\n正文内容..."
     }
     ```
   - Returns created Document/Block ID.

3. **Get Block Kramdown**: `POST http://127.0.0.1:6806/api/block/getBlockKramdown`
   - Body: `{"id": "<BLOCK_OR_DOC_ID>"}`

4. **Append Block**: `POST http://127.0.0.1:6806/api/block/appendBlock`
   - Body:
     ```json
     {
       "data": "要追加的 Markdown 内容",
       "dataType": "markdown",
       "parentID": "<PARENT_DOC_ID>"
     }
     ```
   - **只追加到文末**。往长文档中间插内容不能用它（见下 `insertBlock`）。

5. **Update Block (就地改写)**: `POST http://127.0.0.1:6806/api/block/updateBlock`
   - Body: `{"dataType": "markdown", "data": "新的 Markdown", "id": "<BLOCK_ID>"}`
   - 用于**改已有块的内容**（换表格、修错字、替换段落），不改变位置。
   - 找块 ID 用 SQL：`SELECT id, type, content FROM blocks WHERE root_id='<DOC>' AND type='t'`
     （表格是 `type='t'`，标题是 `type='h'`，段落是 `type='p'`）。

6. **Insert Block (插到指定位置之后)**: `POST http://127.0.0.1:6806/api/block/insertBlock`
   - Body: `{"dataType": "markdown", "data": "内容", "previousID": "<锚点块ID>"}`
   - 长文档中段插入**必须**用它并给出锚点；否则只能追加到文末，章节顺序会错乱。

   ✅ **内核 3.8.9 实测（2026-11-07）：`insertBlock` 传 `previousID` 中段插入已可用**——
   内容正确落在锚点块之后、后续内容之前。3.8.2 上同一调用返回 `code: 0` 却不落地，是旧版 bug，已修。
   `appendBlock`（`parentID`）仍可用，效果等价于文末追加。
   **下面的「整篇重建」只在老版本（≤ 3.8.2）上才需要**：
   1. 用 SQL 取全部块 ID，`deleteBlock` 删光（保留 `type='d'` 文档块本身）
   2. 按 `## ` 二级标题把新内容切块，循环 `appendBlock` 写入
   3. 删除按块 ID 前缀区分新旧（新块 ID 带当天日期前缀，如 `20261026...`）

7. **Delete Block**: `POST http://127.0.0.1:6806/api/block/deleteBlock`（`{"<BLOCK_ID>"}`）

8. **搜索内容（SQL）**: `POST http://127.0.0.1:6806/api/query/sql`
   - Body: `{"stmt": "SELECT id, type, content, hpath FROM blocks WHERE content LIKE '%关键词%' LIMIT 20"}`
   - **思源笔记没有独立的搜索 API 端点**（`/api/search/searchBlock` 返回 404）。搜索走 SQL。
   - 返回块 ID、类型、内容片段、文档路径（hpath）。
   - 块类型：`d`=文档、`h`=标题、`p`=段落、`t`=表格、`c`=代码块。
   - `hpath` 形如 `/文档名/子文档名`，可直接用于 `getBlockKramdown` 取全文。
   - ⚠️ 这是 **LIKE 模糊匹配，不是全文索引**——数据量大时慢。思源界面的搜索用 FTS5，更快。
   - 精确查 ID：`SELECT id, type, content FROM blocks WHERE id='<block_id>'`。

## 搜索

### 方式：SQL LIKE 查询（唯一可用）

```python
def search(keyword, limit=20):
    r = api("/api/query/sql", {
        "stmt": f"SELECT id, type, content, hpath FROM blocks WHERE content LIKE '%{keyword}%' LIMIT {limit}"
    })
    return r.get("data", [])
```

### 返回示例

```json
[
  {"id": "20261008...", "type": "d", "hpath": "/劳动争议维权指南", "content": "劳动争议维权指南"},
  {"id": "20261009...", "type": "p", "hpath": "/劳动争议维权指南", "content": "⚠️ 两个主体都要列为被申请人..."}
]
```

### 拿到 ID 后读全文

```python
api("/api/block/getBlockKramdown", {"id": row["id"]})
```

### 常见搜索场景

| 场景 | SQL |
|---|---|
| 搜内容关键词 | `WHERE content LIKE '%关键词%'` |
| 搜标题 | `WHERE type='h' AND content LIKE '%关键词%'` |
| 搜某文档下 | `WHERE hpath LIKE '/文档名/%' AND content LIKE '%关键词%'` |
| 搜特定块类型 | `WHERE type='t' AND content LIKE '%关键词%'`（表格） |

### 注意

- **SQL 注入**：keyword 来自用户时要转义单引号，或参数化。
- **LIKE 不是 FTS5**：中文分词、相关性排序都没有。量大时用界面搜索。
- **删除后残留**：SQL 可能返回已删块（内存索引未重建），判断存在要看文件树。

## Procedure

### Step 1: Detect Token & Endpoint

> ⚠️ **刚 `createDocWithMd` 完立刻用 SQL 查块会返回 0 条**：内核 SQL 索引有 1–2 秒延迟。
> 建完文档要轮询 `SELECT ... WHERE root_id='<DOC>'` 直到块出现（最多试 5–10 次，每次 sleep 1s），
> 否则会误判为“文档没建成”。判断文档是否存在的权威接口是 `listDocsByPath`，不是 SQL。
Check for running SiYuan process and locate API token from configuration:
```python
import json, os, requests

conf_path = "/var/lib/siyuan/workspace/conf/conf.json"
token = os.environ.get("SIYUAN_TOKEN")
if not token and os.path.exists(conf_path):
    with open(conf_path) as f:
        conf = json.load(f)
        token = conf.get("token")
```

### Step 2: List Target Notebook
Retrieve notebook ID to specify where to store the document:
```python
headers = {
    "Authorization": f"Token {token}",
    "Content-Type": "application/json"
}
res = requests.post("http://127.0.0.1:6806/api/notebook/lsNotebooks", headers=headers, json={}).json()
notebook_id = res["data"]["notebooks"][0]["id"]  # Default or active notebook
```

### Step 3: Create or Append Document
Create a document under the target path:
```python
doc_payload = {
    "notebook": notebook_id,
    "path": "/文档标题",
    "markdown": "# 标题\n\n文档内容..."
}
res = requests.post("http://127.0.0.1:6806/api/filetree/createDocWithMd", headers=headers, json=doc_payload).json()
doc_id = res["data"]
```

## Pitfalls

### 删除块：`removeBlock` 是错的，要用 `deleteBlock`

`POST /api/block/removeBlock` 返回 **HTTP 404**（不存在该端点）。
正确的是 `POST /api/block/deleteBlock`，body 为 `{"id": "<BLOCK_ID>"}`。

### SQL 操作限制与替代方案

思源内核 3.8.2 的 SQL 引擎有限制，以下操作**不可用**，必须走 API：

| 操作 | 错误做法 | 正确做法 |
|:--|:--|:--|
| 改块内容 | `UPDATE blocks SET content = ? WHERE id = ...` | `updateBlock` API（`{"dataType":"markdown","data":新内容,"id":块ID}`） |
| 参数化查询 | `WHERE content LIKE ?` 传 `['%foo%']` | 直接拼接 SQL 字符串（keyword 已转义单引号） |
| 字符串拼接 UPDATE | `content || '追加文本'` | 先用 SQL 读旧内容，再用 `updateBlock` 写完整新内容 |

**为什么**：内核 SQL 引擎不支持参数化查询（`?` 占位符报 `not enough args`），
也不支持字符串拼接运算符（`||` 被当作 unrecognized token）。

**可靠流程**：
```python
# 1. 用 SQL 读旧内容
old = api("/api/query/sql", {"stmt": "SELECT content FROM blocks WHERE id='...'"})["data"][0]["content"]
# 2. 在 Python 里拼接新内容
new = old + "追加的内容"
# 3. 用 updateBlock 写回
api("/api/block/updateBlock", {"dataType":"markdown","data":new,"id":"..."})
```

## 整篇重建文档（仅 ≤3.8.2 需要；3.8.9+ 先用 insertBlock）

3.8.9 已修复 `insertBlock`+`previousID`，中段改动用它即可；本节的整篇重建只在旧内核上才是唯一办法：

1. **取全量块**：`SELECT id, type, content FROM blocks WHERE root_id='<DOC>'`
2. **删光**：逐个 `deleteBlock`，**跳过 `type='d'` 的文档块本身**
3. **写入**：按 `## ` 二级标题把新内容切块，循环 `appendBlock`（`parentID`=文档ID）
4. **区分新旧块**：新写入的块 ID 带当天日期前缀（如 `20261026...`），
   旧块是历史前缀（如 `20261009...`）——按前缀过滤即可精确删除
5. **回读验证**：`code: 0` 不等于成功，必须用 `getBlockKramdown` 检查预期字符串真的在

⚠️ **SQL 查询可能有缓存**：连续查同一文档时，`SELECT ... FROM blocks` 可能返回旧结果。
以 `getBlockKramdown` 为准。

### 块类型必须匹配，否则内容被静默吞掉

`updateBlock` / `insertBlock` 传 markdown 时，**目标块的节点类型决定了能容纳什么**。
把列表塞进一个已有的**段落块**（`NodeParagraph`）会被静默丢弃，接口仍返回 `code: 0`——
不报错，但内容没了。报错形态是：

```
-1 invalid block structure: NodeList [...] cannot contain NodeParagraph [...]
```

规则：

| 目标块类型 | 能放 | 不能放 |
|:--|:--|:--|
| 段落 `NodeParagraph` | 纯文本、行内链接 | 列表、表格、标题 |
| 列表 `NodeList` | 列表项 `- ` | 段落 |
| 表格 `NodeTable` | 表格 | 段落、列表 |

**正确做法**：想「一段说明 + 下面跟列表」，先 `updateBlock` 只写说明文字，
再 `insertBlock` 单独插一个列表块（`previousID` 指向该段落）。

**回读验证必须做**：`code: 0` 不等于内容写进去了，尤其对段落块。
用 `getBlockKramdown` 取回，检查**预期的字符串**（链接文本、文件名）真的在。

### 附件链接的坑：待办简写 ≠ 链接

在待办清单里写 `assets/xxx.{mht,pdf}` 这种简写，**在笔记里不会渲染成链接**，
用户点开是无效的。附件必须写成完整的 Markdown 链接：

```markdown
- [文件名.pdf](assets/文件名.pdf)
```

### 删除文档：`removeDoc` 必须传全 `notebook`+`id`+`path`

3.8.9 上只传 `id` 会报 `code: -1, msg: Field [notebook] is required`；补了 `notebook` 又要 `path`。
**三个字段齐了才 `code: 0` 且真的删掉**：

```json
{"notebook":"<NOTEBOOK_ID>","id":"<DOC_ID>","path":"/文档名"}
```

删完用 `listDocsByPath`（文件树，用户视角，权威）确认，不要只信返回值：

```python
r = api("/api/query/sql", {"stmt": "SELECT id FROM blocks WHERE id='<doc_id>'"})
print("还在吗:", bool(r.get("data")))
```

若仍在，直接磁盘层面处理（更可靠）：

```python
import shutil, os
DATA = "/var/lib/siyuan/workspace/data/<notebook_id>"
TRASH = "/var/lib/siyuan/workspace/data/.trash"
os.makedirs(TRASH, exist_ok=True)
shutil.move(f"{DATA}/{doc_id}.sy", f"{TRASH}/{doc_id}.sy")
```

### 索引刷新：没有 refreshFiletree 端点

`/api/filetree/refreshFiletree` 和 `/api/filetree/rebuildIndex` 在 3.8.2 上**不存在（404）**。
磁盘删文件后，SQL 查询仍会返回旧记录（内核内存索引未重建）。

**唯一可靠办法：重启内核**，或从思源界面手动触发“重建索引”。
`/api/sqlite/flushTransaction` 只刷事务，**不重建索引**。

### 验证要用文件树，不要只看 SQL

写操作后必须核实，不要只信返回的 `code: 0`。但**两个查询源不等价**：

| 查询 | 反映什么 | 用途 |
|:--|:--|:--|
| `POST /api/filetree/listDocsByPath`（`{"notebook":...,"path":"/"}`） | **内核文件树 = 用户实际看到的** | **判断文档增删的权威依据** |
| `POST /api/query/sql`（`SELECT ... FROM blocks WHERE type='d'`） | 内核内存索引 | 查内容/元数据，**但删除后有残留** |

**磁盘上已删的文档，SQL 仍可能查到**（内存索引未重建）。判断"文档是否真的没了"
要看**文件树**；只看 SQL 会误判为删除失败而反复重试。反之，查内容、找 ID 用 SQL 更方便。

```python
# 权威：内核文件树（用户视角）
api("/api/filetree/listDocsByPath", {"notebook": NB, "path": "/"})

# 便捷：按类型/内容查块
api("/api/query/sql", {"stmt": "SELECT id, content, hpath FROM blocks WHERE type='d' ORDER BY updated DESC"})
```

### 其他注意

- `Authorization` 头必须用 `Token ` 前缀（大写 T，后跟空格）。
- 追加内容用 `appendBlock`，需要 `parentID` = 文档 ID。
- 读取文档用 `getBlockKramdown`，传入文档或块的 ID。

## 读笔记的磁盘直读法（内核未跑 / token 未知时的退路）

工作区数据是**明文 JSON 存在磁盘上**的，不经过内核也能读。内核未运行时、或
token 丢失时，直接读 `.sy` 文件比找 token 快：

```bash
# 先按内容定位文件，不必先知道 notebook ID / doc ID
grep -rl "关键词A\|关键词B" /var/lib/siyuan/workspace/data --include='*.sy'

# 或枚举全部文档
find /var/lib/siyuan/workspace/data -name '*.sy'    # 每篇文档一个文件
```

按内容 `grep` 比先调 API 列笔记本再列文档快得多——几个关键词就能直接命中目标 `.sy`，
尤其适合「只想把某个案子的数字调出来」这种读多写少的场景。

`.sy` 是嵌套 JSON，文本在不同字段名下（**容易写错**）：

| 节点类型 | 文本字段 |
|:--|:--|
| `NodeText` | **`Data`** |
| `NodeTextMark`（加粗/代码等） | **`TextMarkTextContent`** |
| `NodeDocument` | 标题在 `Properties.title` |

只认 `Text` 字段会得到一堆空字符串。渲染器要同时取 `Data` 与
`TextMarkTextContent`，并按 `Type` 补 Markdown 标记（`NodeHeading` → `#`、
`NodeParagraph` → 换行、`NodeListItem` → `- `、`strong` → `**`）。

> 直读的代价：**看不到内核的实时状态**，也拿不到块 ID。写操作仍应走 API；
> 直读只用于「把内容读出来」这个场景。

### 可用提取器（避免「文本块数: 0」）

按 `Type` 分支写遍历很容易抽到空字符串——直接递归整棵树、同时收两个文本字段最稳：

```python
def extract_sy_text(path):
    import json
    buf = []
    def walk(n):
        if isinstance(n, dict):
            for k in ("Data", "TextMarkTextContent"):
                v = n.get(k)
                if isinstance(v, str) and v.strip():
                    buf.append(v)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(json.load(open(path)))
    return "".join(buf)
```

要点：

- 顶层是 `{ID, Spec, Type, Properties, Children}`，**正文在 `Children` 里**；
  表格单元格也在 `Children` 下，所以不要按 `Type` 白名单过滤，否则表格数据全丢。
- 段落文字在 `NodeText.Data`，加粗/代码等行内标记在 `NodeTextMark.TextMarkTextContent`。
  两者都要收，且**按出现顺序拼**，否则会丢失上下文（数字与其说明被拆开）。
- 收完做一次去重保序，软链接/重复节点会让同一段话出现两次。

**命中多个 `.sy` 时先分清是哪一个**：`grep -rl` 会同时命中 `data/<notebook>/`
的正式版和 `data/.trash/` 的历史副本；同一主题还常有两份（完整版 vs 脱敏分享版）。
**先读 `Properties.title` 再读正文**，不要拿 `.trash` 里的旧版当现状——那里的数字
可能已被后续修正过。

## 长文档维护：追加会造成重复与错序

**只靠 `appendBlock` 累积的文档，跨几次会话后必然出问题**：

- **章节错序**——想改第三章，但只有 append 可用，新内容落到了文末（第十七章后面
  出现「11.6」）。
- **重复章节**——同一主题被多次追加（「当前状态」出现在第十五章和 16.3；证据清单
  在第七章和第十三章各有一套）。
- 用户会直接抱怨「内容很长，不乏重复，该合并合并」。

**规则**：

- 追加前先 `getBlockKramdown` 读全文，确认新内容**真的没有**等价章节。
- 要改中段或插入章节，用 `updateBlock` / `insertBlock`（给 `previousID` 锚点），
  **不要用 append 硬塞到文末**。
- 章节标题里**不要写「新增/更新」字样**——累积几轮后毫无意义。版本信息集中写在
  文档头部一行（建档 / 最后合并 / 状态）。
- **重复积累到一定程度时，直接重写成一份合并版**（比逐块打补丁干净）：
  1. `getBlockKramdown` 取全文，提取所有 `^##` / `^###` 标题核对结构；
  2. 合并同义章节、按逻辑重排、删「新增」字样；
  3. `createDocWithMd` 写一份新文档（新标题如「…-合并版」）；
  4. **逐项校验关键内容没丢**（把此前的关键数字/案号/人名做成 checklist 比对新旧）；
  5. 旧文档移到回收站（`data/.trash/`，不要直接删——留回滚余地）。
- 重写会**丢块 ID**，之后引用的块引用会失效；纯知识型笔记（无块引用）可接受。

### 改数字前先查出处，别把「有来源的记录」当笔误

文中两个数字对不上时（一处写 48.5 小时、另一处按公式反推出 55.5 小时），**先全文搜这个数字出现在哪几处、每处的上下文是什么**，再判断哪个错：

```python
kd = api("/api/block/getBlockKramdown", {"id": DOC})["data"]["kramdown"]
for num in ["48.5", "2,410.70"]:
    for line in kd.split("\n"):
        if num in line: print(line.strip()[:120])
```

**为什么**：同一份材料里的数字常来自不同源头——48.5h 是 HR 系统审批记录的原始值，55.5h 是从工资条反推的结果。两者之差本身是**发现**（部分加班没走审批），不是笔误。把它当错误改掉，等于销毁证据，而且改完两处还是对不上。

判据：**能追到原始出处的数字，只改解读、不改数字**；追不到出处的才可以按错误修正。修正时写明原值、新值与理由，不要静默替换。

### 合并两节：删区间 + 重新插入，不要叠「已作废」

清理重复或矛盾章节时，把旧内容**整段删掉再写一份**，而不是在旧节上加一句「已被 X 取代」——层层作废标记本身就是用户抱怨的那种重复。

1. 从 kramdown 截出区间（起点标题 → 下一个同级标题），抽出区间内全部块 ID；
2. 逐个 `deleteBlock`（行内标记的 ID 会失败，忽略即可）；
3. 取**区间之前那一块**做锚点，`insertBlock` 写合并后的新内容；
4. 全文 `count` 旧数字，确认无残留。

```python
ids = re.findall(r'\{:\s*id="([^"]+)"', kd[i_start:i_end])
for bid in ids: api("/api/block/deleteBlock", {"id": bid})
anchor = re.findall(r'\{:\s*id="([^"]+)"', kd[:i_start])[-1]
api("/api/block/insertBlock", {"dataType":"markdown","data":new_md,"previousID":anchor})
```

**同一个数字会散落在别处**：同一笔金额可能同时出现在结论段、请求事项、文末修正说明里。删掉目标节不等于清干净——必须全文搜旧值逐块 `updateBlock`，否则用户会在同一份材料里看到两个数。

**跑到文末的孤立小节**（本该在第四节、却出现在末尾的「4.7 修正说明」这类）是长期 append 累积的产物，合并时一并删除，不要留在文末。

## 附件归档：一律先转成单文件 HTML，不要存 .mht

用户明确要求「不要用 mht 格式」——`.mht` 在手机和多数编辑器里打不开，归档进去等于没存。公司系统导出的 `.mht` 一律先转成**单文件 HTML**（`cid:` 资源内嵌为 data URI），再链接进笔记。

```bash
python3 ~/.hermes/skills/note-taking/siyuan-note/scripts/mht2html.py \
  "<源.mht>" "/var/lib/siyuan/workspace/data/assets/<主体+类型+日期>.html"
chown siyuan:siyuan /var/lib/siyuan/workspace/data/assets/*.html
chmod 644 /var/lib/siyuan/workspace/data/assets/*.html
```

- 文件名带主体标识（姓名或工号）和日期，避免撞名。
- 转完**必须回读校验**：抽出纯文本，确认关键金额、工号、日期都在。
- **校验字符串要照抄原文格式**：HR 页面金额常不带千分位（`6118.79` 而非 `6,118.79`），拿带逗号的串去搜会全部落空，看上去像转换失败。
- 原始 `.mht` 可留作备份，但**笔记里的链接必须指向 `.html`**；改格式后全文搜一遍 `.mht`，把残留引用逐块替换干净。
- 引用用完整 Markdown 链接：`[显示名](assets/文件名.html)`。

## 分享版脱敏：人名全量掩码

HR 系统提取的人名**全部需要掩码**，不限于当事人：

| 角色 | 脱敏方式 |
|:--|:--|
| 申请人本人 | 姓名 → `某某` |
| 同事 / 审批人 | 姓名 → `某某`（如朱亚男→朱某某、胡尔贝→胡某某）|
| 紧急联系人 | 姓名 → `某某` + 手机掩码 |
| 被申请人法定代表人 | 若姓名已知也掩码 |

规则：**凡 HR 系统记录中出现的人名，无一例外**——审批流里的人是真实存在的人，泄露同样构成风险。

脱敏后必须回读校验：逐串 `count` 确认所有真实姓名/手机号/证件号/地址/工号均为 0。

### 脱敏顺序陷阱：宽泛替换先做会污染精确替换

当多个替换规则有重叠时（如"裕民县"→"新疆塔城地区裕民县" 与 "库勒村友好巷520号"→"（详细地址略）"），
**先做精确/长匹配，再做宽泛替换**。否则宽泛替换先把原文中的"新疆"吞掉，
后续精确替换找不到目标，导致"新疆新疆"这类重复残留。

正确顺序：
```python
# ① 先精确长匹配
s = s.replace("裕民县察汗托海牧场库勒村友好巷520号", "新疆塔城地区裕民县")
# ② 再宽泛匹配
s = s.replace("裕民县", "新疆塔城地区裕民县")  # 此时不会命中已替换的部分
```

### appendBlock 的 parentID 行为

`appendBlock` 传 `parentID=文档ID` 时，内容追加到文档**末尾**（在文档元数据块之后）。
在 kramdown 回读中，追加的内容可能出现在文档头部——这不是内容丢失，是 kramdown
序列化顺序与块 ID 顺序不一致导致的显示问题。**以 kramdown 全文搜索验证内容是否在**，
不要只看块顺序。