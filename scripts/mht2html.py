#!/usr/bin/env python3
"""MHT/MHTML -> 单文件 HTML，cid: 资源内嵌为 data URI。

用法：
    python3 mht2html.py in.mht out.html [in2.mht out2.html ...]

适用：企业内部 HR 系统（工资条、假勤在办、移动档案等）导出的 .mht。
转换后是自包含的 .html，可直接放进思源 assets 并在手机上打开。
"""
import email
import re
import base64
import sys
import os
from email import policy


def convert(src: str, dst: str) -> dict:
    msg = email.message_from_binary_file(open(src, 'rb'), policy=policy.compat32)

    # 收集 cid / Content-Location -> data URI
    resources = {}
    for part in msg.walk():
        ctype = part.get_content_type()
        if ctype.startswith('multipart/'):
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        uri = f"data:{ctype};base64,{base64.b64encode(payload).decode()}"
        cid = (part.get('Content-ID') or '').strip().strip('<>')
        if cid:
            resources[cid] = uri
        loc = (part.get('Content-Location') or '').strip()
        if loc:
            resources[loc] = uri

    html_part = None
    for part in msg.walk():
        if part.get_content_type() == 'text/html':
            html_part = part
            break
    if html_part is None:
        raise SystemExit(f"没有 HTML 部分: {src}")

    raw = html_part.get_payload(decode=True)
    text = None
    for enc in ('utf-8', 'gb18030', 'gbk'):
        try:
            t = raw.decode(enc)
        except UnicodeDecodeError:
            continue
        # 选中文字符最多的解码方式；UTF-8 能无损解出就直接用
        if text is None or len(re.findall(r'[\u4e00-\u9fff]', t)) > len(re.findall(r'[\u4e00-\u9fff]', text)):
            text = t

    def repl(m):
        key = m.group(1)
        return resources.get(key, m.group(0))

    text = re.sub(r'(?i)cid:([\w\-.@%]+)', repl, text)
    # 指向不存在资源的 link 去掉，避免打开时报错
    text = re.sub(r'(?is)<link[^>]+href="cid:[^"]*"[^>]*>', '', text)
    if '<meta' in text and 'charset' not in text[:1200].lower():
        text = text.replace('<head>', '<head><meta charset="utf-8">', 1)

    with open(dst, 'w', encoding='utf-8') as f:
        f.write(text)

    return {"src": os.path.basename(src), "dst": os.path.basename(dst),
            "size": os.path.getsize(dst), "resources": len(resources)}


if __name__ == '__main__':
    args = sys.argv[1:]
    if not args or len(args) % 2:
        raise SystemExit(__doc__)
    for s, d in zip(args[0::2], args[1::2]):
        print(convert(s, d))
