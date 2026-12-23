# MHT 文件内容提取（以企业内部 HR 系统页面为例）

> 适用范围：用户上传 `.mht` / `.mhtml` 文件，内容来自企业内部 HR 系统的页面（如加班申请、移动档案、工资条等）。
> 这类页面通常是 AngularJS 单页应用，静态快照里只有表单模板，数据需通过解析提取。

## 第零步：先判编码（否则整篇是乱码）

公司内网 HR 系统导出的 MHT，HTML 部分常常是 **GBK/GB18030** 而不是 UTF-8。
下面两种写法都会安静地产生乱码，而且不报错：

- `open(p,"rb").read().decode("utf-8", errors="replace")` → 每个汉字变成 `�`
- `email.message_from_binary_file(f, policy=policy.default)` 后用 `part.get_content()`
  → 即使声明了 charset 也可能解错，出来是成串的 `���������`

正确顺序是**三级判定，不要跳过第一级**：

1. **先读 HTML 段自己的 `<meta charset>`**。这类页面几乎都写了，`utf-8` 与 `gbk` 都常见；照它解就是对的。
2. 没写、或明显不对时，才回退到候选编码轮试。
3. 落盘/回读**必须用同一编码**——把已解码的 str 写成 UTF-8 文件，再按 GBK 读回来，会得到「瀹告彃鐣閹」这类**二次乱码**，看起来像源文件坏了，实际是自己绕进去的。

**「选中文字符数最多的」这个启发式不可靠**，别当主判据：GBK 解 UTF-8 字节会产出成串**合法汉字**（`鍔犵彮`、`宸插畬鎴`、`瀹告彃`），CJK 计数照样几百，**而且往往比正确答案更高**——照这条规则选，必然选到错误的那一版。真正的特征是这些字**全是生僻偏旁组合、读不通**。看到这类字，意思就是「编码用反了」，换另一个再解一次即可，不用怀疑文件。

判据换成两条硬条件：`\ufffd`（替换符）占比极低 **且** 能命中任意常用字（`的/年/月/日/申请/加班/审批/工资`）。这两条同时成立才算解对；只数 CJK 会稳定放过乱码。

拿到字节后这样试：

```python
import email, re
from email import policy

def html_bytes(mht_path):
    msg = email.message_from_binary_file(open(mht_path, "rb"), policy=policy.compat32)
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            return part.get_payload(decode=True)   # 关键：decode=True 拿字节
    return None

def declared_charset(raw):
    m = re.search(rb'charset=["\']?([-\w]+)', raw[:4096], re.I)
    return m.group(1).decode("ascii", "ignore").lower() if m else None

COMMON = ("的", "年", "月", "日", "申请", "加班", "审批", "工资")

def decode_mht(raw):
    # ① 页面声明的 charset 优先——这类页面基本都写了
    enc = declared_charset(raw)
    if enc:
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            pass
    # ② 回退：按「读得通」判，不按汉字数量判
    for enc in ("utf-8", "gb18030", "gbk"):
        try:
            t = raw.decode(enc)
        except UnicodeDecodeError:
            continue
        if t.count("\ufffd") < len(t) * 1e-4 and any(w in t for w in COMMON):
            return t
    return None

raw = html_bytes(path)
text = decode_best(raw)
print("中文字符数:", len(re.findall(r"[\u4e00-\u9fff]", text)))
```

**验收标准**：中文字符数应该是几百以上，且**连续读三行能读通**（有成句的中文，不是一堆偏旁组合）。只数 CJK 字符数会放过「鍔犵彮」类假成功；只有个位数或成串
`�` 才是编码选错——乱码里的数字虽然还是对的，但字段名全丢，无法对应到具体
项目（这是最危险的情况：数字看上去能读，写进卷宗就是一堆无标签的数）。

## 快速提取脚本（假设已是 UTF-8）

下面的脚本假定已拿到正确解码的 `raw`；若原文是 GBK，先走上面第零步。

```python
import re, html

def extract_mht_text(mht_path):
    raw = open(mht_path, "rb").read().decode("utf-8", errors="replace")
    m = re.search(r'boundary="([^"]+)"', raw)
    boundary = m.group(1)
    parts = raw.split("--" + boundary)
    for i, p in enumerate(parts):
        ct = re.search(r'Content-Type:\s*([^\r\n]+)', p)
        if ct and 'text/html' in ct.group(1):
            body = p.split("\r\n\r\n", 1)[1] if "\r\n\r\n" in p else p
            body = body.split("--" + boundary)[0]
            # 去脚本/样式
            txt = re.sub(r'<script[\s\S]*?</script>', ' ', body, flags=re.I)
            txt = re.sub(r'<style[\s\S]*?</style>', ' ', txt, flags=re.I)
            txt = re.sub(r'<[^>]+>', '\n', txt)
            txt = html.unescape(txt)
            lines = [l.strip() for l in txt.split("\n")
                     if l.strip() and l.strip() != '\xa0']
            return {
                "segment": i,
                "text": "\n".join(lines),
                "line_count": len(lines)
            }
    return None
```

## 关键判断：数据在静态快照里吗？

**数据是否存在于 MHT 中，取决于页面在保存时数据是否已经渲染到 HTML 里，
而非页面类型。** AngularJS 页面有两种数据加载方式：

| 加载方式 | MHT 是否含数据 | 判断方法 |
|:--|:--|:--|
| **服务端渲染（SSR）** | ✅ 数据在 HTML 中 | 提取文本后搜具体日期/金额/人名，能找到具体值 |
| **浏览器端 AJAX 加载** | ❌ MHT 只有表单模板 | 全是字段标签（如 `加班日期`、`开始时间`）而无具体值 |

**快速判断法**：提取文本后搜索具体日期（`2026-09`）、金额数字、人名。
找到具体值 → 数据在；只有标签无值 → 数据未加载。

> ⚠️ 不要凭页面类型做判断。之前经验说「加班申请/移动档案通常不含」，
> 但「已完成假勤在办」页面在服务端渲染了逐日审批数据，MHT 里完整存在。
> 同一个 HR 系统的不同页面，数据加载方式可能不同。

## 已知含数据的页面类型（盐津铺子 HR 系统）

以下页面保存为 MHT 后，数据完整存在于静态快照中（已验证）：

| 页面 | 数据内容 | 提取方法 |
|:--|:--|:--|
| **已完成假勤在办** | 逐日加班记录：审批编号、起止时间、时长、审批状态 | 直接提取文本，按换行分段 |
| **移动档案** | 员工档案字段：集团内工作经历、所属行政组织、职位、健康证 | 提取文本后按表格/字段对分析 |
| **加班申请** | 表单模板 + 审批人/时间（部分数据） | 提取文本搜审批人姓名 + 时间戳；**不含逐日加班记录**（那是「假勤在办」页的数据） |

## 假勤在办页面的数据提取模式

「已完成假勤在办」是列表页，每条审批记录包含：

```
审批编号（如 AI706-20260928-0251）
审批状态（如 审批通过）
开始时间（如 2026-09-22 18:00）
结束时间（如 2026-09-22 21:30）
时长（如 3.50 小时）
```

提取后用空行分隔每条记录，按换行分段即可得到结构化列表。

## 数据未加载时的补救

1. **用浏览器打开 MHT**（`browser_exec` 或本地浏览器），页面加载后数据通过 JavaScript 刷新
2. **直接在 HR 系统里截图/录屏**（和移动档案、工资条同一系统）
3. **从工资条等已有证据反推**（加班类型、时长、审批人等有时可从工资条分项推断）

## 转成单文件 HTML（归档用）

提取文本只用于分析；**归档要的是能打开的页面**。用 `scripts/mht2html.py` 把
`.mht` 转成自包含 `.html`（`cid:` 内嵌为 data URI）：

```bash
python3 ~/.hermes/skills/note-taking/siyuan-note/scripts/mht2html.py \
  "工资条.mht" "assets/工资条-姓名-2026年10月第1次.html"
```

校验时**不要用 `<img>` 数量判断成败**——这类页面多用 CSS 图标而非 `<img>`，
`<img>` 恒为 0 也属正常；判据是「无残留 `cid:` 引用」+「正文关键数字都在」。

## 列表页记录的解析模式

「已完成假勤在办」每条记录固定 6 行，按行窗口匹配最稳：

```
加班申请
AI706-20261029-0089
审批通过
2026-10-02 21:30
2026-10-03 09:30
11.50 小时
```

- 页面用 div 排版，**没有 `<tr>`**，按表格标签抓会得到 0 行；只能先剥标签再按行切。
- `加班申请` 是记录起点，命中就读后 5 行，读完 `i += 6`，否则会重复匹配。
- **跨零点的记录按开始日期归类**（21:30 → 次日 09:30 算前一天），否则整段工时会被算到下一天。
- 时长字段偶尔与起止时间不符（18:00–21:30 却只记 1.00 小时），这类异常单独列出问用户，不要自行修正。
- 同一批次编号覆盖多条记录，按 start 日期分组后统计天数与小时数，再按日期类型（工作日/周末/法定节假日）分桶。

## 逐日导出的打卡明细：一份文件里是「全月月历 + 当天状态」

考勤／打卡明细页不支持区间导出，只能一天一个文件（`9.1.mht` … `9.30.mht`）。每份都渲染
**整月月历**，只有底部那段是当天状态——30 份里有 29 份的月历是重复的，不必逐页看。

解析顺序：

1. 读任意一份取**月历**，得到全月班次安排（如 `新疆车间晚班(21:30-05:30)`、`新疆车间白班(09:30-17:30)`）；
2. 再逐份定位 `2026-09-DD` 那一行，读其后 3–4 行拿当天状态与起止时间；
3. 汇总成「日期 → 班次 / 出勤 h / 加班 h」一张表。

```python
idx = [k for k, l in enumerate(lines) if re.match(r'2026-09-\d\d$', l)]
seg = lines[idx[0]:idx[0] + 8]      # 状态行、时间行都紧跟选中日期
```

状态写法不统一，正则需要分开抓，不要按固定位置取：

```python
ot  = re.search(r'加班\s*([\d.]+)\s*h', status)   # 也出现在“加班 3.5h出勤 8.0h”连写里
tt  = re.search(r'出勤\s*([\d.]+)\s*h', status)   # 只有出勤时单独出现
```

**月历上的班次有无，是判定「休息日」的依据**：某天无班次、出勤 0、只记加班，即使落在
周一到周五，那天也是他的休息日（2 倍），不能按工作日算。判据是排班表，不是星期几。