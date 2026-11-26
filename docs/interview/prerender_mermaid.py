# -*- coding: utf-8 -*-
"""把生成的 HTML 里的 mermaid 源码预渲染成内联 SVG。

为什么要这一步：某些预览器（IDE 内置预览、沙箱 iframe）不执行 JavaScript，
mermaid 就永远不会渲染，页面上只剩源码。预渲染后，图直接内联在 HTML 里，
不依赖脚本也能显示。

用法：
    python prerender_mermaid.py [NearGo-简历五大问题.html]

依赖：本机 Edge（headless 渲染 mermaid）+ lxml。
"""
import html as html_mod
import json
import os
import re
import subprocess
import sys
import tempfile

import lxml.etree as ET
import lxml.html as LH

BASE = os.path.dirname(os.path.abspath(__file__))
EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]
BLOCK_RE = re.compile(r'<div class="mermaid" data-rendered="0">(.*?)</div>', re.S)


def find_browser():
    for p in EDGE_CANDIDATES:
        if os.path.exists(p):
            return p
    sys.exit("未找到 Edge/Chrome，无法预渲染 mermaid")


def build_render_page(sources, out_path):
    payload = json.dumps(sources, ensure_ascii=False)
    page = """<!doctype html><html><head><meta charset="utf-8"><title>pending</title></head>
<body><div id="wrap"></div>
<script src="vendor/mermaid.min.js"></script>
<script>
const sources = %s;
mermaid.initialize({
  startOnLoad: false,
  theme: 'default',
  securityLevel: 'loose',
  themeVariables: { fontSize: '12px' },
  flowchart: { htmlLabels: false }
});
(async () => {
  const nodes = [];
  for (let i = 0; i < sources.length; i++) {
    const d = document.createElement('div');
    d.className = 'mermaid';
    d.id = 'm' + i;
    d.textContent = sources[i];
    document.getElementById('wrap').appendChild(d);
    nodes.push(d);
  }
  try {
    await mermaid.run({nodes: nodes});
    document.title = 'DONE';
  } catch (e) {
    document.title = 'ERR:' + (e && e.message ? e.message : e);
  }
})();
</script></body></html>""" % payload
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)


def render(browser, page_path):
    fd, dom_path = tempfile.mkstemp(suffix=".html")
    os.close(fd)
    profile = os.path.join(tempfile.gettempdir(), "dsh-mermaid-profile")
    cmd = [
        browser, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--user-data-dir=" + profile,
        "--dump-dom", "--virtual-time-budget=30000",
        "file:///" + page_path.replace("\\", "/"),
    ]
    with open(dom_path, "w", encoding="utf-8") as f:
        subprocess.run(cmd, stdout=f, stderr=subprocess.DEVNULL, check=False)
    return dom_path


def extract_svgs(dom_path, count):
    root = LH.parse(dom_path).getroot()
    svgs = []
    for i in range(count):
        node = root.get_element_by_id("m%d" % i)
        inner = "".join(ET.tostring(c, encoding="unicode") for c in node)
        if "<svg" not in inner:
            raise SystemExit("第 %d 张图没有渲染出 SVG，检查 mermaid 语法" % (i + 1))
        if 'aria-roledescription="error"' in inner or "Syntax error" in inner:
            raise SystemExit("第 %d 张图渲染成错误图（mermaid 语法错误），检查源码" % (i + 1))
        svgs.append(inner)
    return svgs


def prerender_file(html_path):
    with open(html_path, encoding="utf-8") as f:
        page = f.read()

    raw_blocks = BLOCK_RE.findall(page)
    if not raw_blocks:
        return 0
    sources = [html_mod.unescape(b) for b in raw_blocks]
    print("待渲染 mermaid 块：%d" % len(sources))

    browser = find_browser()
    render_page = os.path.join(BASE, "_mermaid_render.html")
    build_render_page(sources, render_page)
    try:
        dom_path = render(browser, render_page)
        svgs = extract_svgs(dom_path, len(sources))
    finally:
        if os.path.exists(render_page):
            os.remove(render_page)

    idx = [0]

    def repl(_m):
        svg = svgs[idx[0]]
        idx[0] += 1
        return '<div class="mermaid" data-rendered="1" data-processed="true">' + svg + "</div>"

    page = BLOCK_RE.sub(repl, page)
    if idx[0] != len(sources):
        sys.exit("替换数量不匹配：%d/%d" % (idx[0], len(sources)))
    # 图已经全部内联成 SVG，必须移除 mermaid 库：v10 默认 startOnLoad=true，
    # 页面加载时会把「已经含 SVG 的 .mermaid 节点」当源码再解析一遍，结果就是满屏
    # "Syntax error in text" 炸弹图。
    page = page.replace('<script src="vendor/mermaid.min.js"></script>', "")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(page)
    return idx[0]


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "NearGo-简历五大问题.html"
    n = prerender_file(os.path.join(BASE, target))
    print("完成：%d 张图已内联为 SVG" % n)


if __name__ == "__main__":
    main()