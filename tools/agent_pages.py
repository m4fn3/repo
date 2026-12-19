#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WECHAT_ID = "henan-0318"

PRODUCTS = {
    "k2geisland": dict(name="K2geIsland", icon="K2geIsland.png", catch="彩色、透明、通知——让灵动岛更好看", yen=750, usd="4.99"),
    "myrtle": dict(name="Myrtle", icon="Myrtle.png", catch="简单手势，轻松分屏、小窗", yen=1000, usd="5.99"),
    "k2gecamen": dict(name="K2gecamen", icon="K2gecamen.png", catch="不用打开相机，随时随地后台录像", yen=1000, usd="5.99"),
    "mikkyy-pro": dict(name="Mikkyy Pro", icon="Mikkyy.png", catch="轻量主题引擎，让主题无处不在", yen=800, usd="4.99"),
}

import importlib.util
_spec = importlib.util.spec_from_file_location("site", Path(__file__).resolve().parent / "site.py")
_site = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_site)
GA4 = "    " + _site.GA_SNIPPET

STYLE = """    <style>
      .agent{max-width:560px;margin:0 auto;padding:8px 18px 28px;box-sizing:border-box}
      .agent h1{font-size:22px;margin:18px 0 6px}
      .agent .lead{color:#555;margin:0 0 16px;line-height:1.6}
      .wx{box-sizing:border-box;border:2px solid #07c160;border-radius:14px;padding:16px;text-align:center;margin:0 0 18px}
      .wx .label{font-size:14px;color:#555}
      .wx .id{font-size:30px;font-weight:700;letter-spacing:.5px;margin:6px 0 12px;user-select:all;-webkit-user-select:all}
      .wx .btns{display:flex;gap:10px;justify-content:center;flex-wrap:wrap}
      .wx button,.wx a.btn{font-size:17px;font-weight:600;border-radius:10px;padding:11px 18px;border:0;cursor:pointer;text-decoration:none}
      .wx button{background:#07c160;color:#fff}
      .wx a.btn{background:#eefaf3;color:#07a152}
      .wx .done{color:#07a152;font-size:14px;height:18px;margin-top:8px}
      .steps{padding-left:22px;line-height:1.8;margin:0 0 18px}
      .alt{border-top:1px solid #ddd;padding-top:14px;color:#555;line-height:1.7}
    </style>"""


def page() -> str:
    names = {slug: p["name"] for slug, p in PRODUCTS.items()}
    return f"""<!DOCTYPE html>
<html lang="zh-Hans">
<head>
    <meta charset="utf-8">
{GA4}
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="robots" content="noindex, nofollow">
    <title>用支付宝 / 微信支付购买 mafu 的插件</title>
    <meta name="description" content="通过官方经销商，用支付宝或微信支付购买 mafu 的插件许可证密钥。">
    <link rel="canonical" href="https://mafu.dev/zh-hans/agent/">
    <meta property="og:type" content="website">
    <meta property="og:site_name" content="mafu's repo">
    <meta property="og:url" content="https://mafu.dev/zh-hans/agent/">
    <meta property="og:title" content="用支付宝 / 微信支付购买 mafu 的插件">
    <meta property="og:description" content="通过官方经销商，用支付宝或微信支付购买 mafu 的插件许可证密钥。">
    <meta property="og:image" content="https://mafu.dev/web/images/icon-192.png">
    <link rel="stylesheet" href="../../web/css/style.css"/>
    <link rel="icon" href="../../web/images/favicon.ico"/>
    <link rel="apple-touch-icon" href="../../web/images/apple-touch-icon.png"/>
{STYLE}
</head>
<body>
<header class="site_head">
    <nav class="site_head_nav" aria-label="Site">
        <a class="site_head_home" href="../"><img src="../../web/images/home-64.png" alt="" width="22" height="22">首页</a>
    </nav>
</header>
<main class="agent">
    <h1>用支付宝 / 微信支付购买</h1>
    <p class="lead">通过官方经销商购买 <span class="pname">mafu 的插件</span> 的许可证密钥。</p>
    <div class="wx">
        <div class="label">经销商微信号</div>
        <div class="id" id="wxid">{WECHAT_ID}</div>
        <div class="btns">
            <button type="button" id="copy">复制微信号</button>
            <a class="btn" id="open" href="/go/wechat">打开微信</a>
        </div>
        <div class="done" id="done" aria-live="polite"></div>
    </div>
    <ol class="steps">
        <li>在微信「添加朋友」中粘贴微信号，添加经销商。</li>
        <li>告诉经销商要购买的插件（<span class="pname">插件名称</span>），用支付宝或微信支付付款（含少量手续费）。</li>
        <li>收到许可证密钥后，在「设置」中该插件的页面激活。</li>
    </ol>
    <p class="alt">
        也可以用国际信用卡直接购买：<a id="card" href="../">在插件页面点击「国际信用卡」</a>
    </p>
</main>
<div class="footer">
    © 2023-2026 mafu
</div>
<script>
(function () {{
  var names = {json.dumps(names, ensure_ascii=False)};
  var id = "{WECHAT_ID}", done = document.getElementById("done");
  var p = new URLSearchParams(location.search).get("p") || "";
  if (!Object.prototype.hasOwnProperty.call(names, p)) p = "";
  var q = p ? "?p=" + encodeURIComponent(p) : "";
  if (p) {{
    document.querySelectorAll(".pname").forEach(function (e) {{ e.textContent = names[p]; }});
    var card = document.getElementById("card");
    card.href = "/buy/" + p; card.rel = "nofollow"; card.textContent = names[p] + "（国际信用卡）";
  }}
  document.getElementById("open").href = "/go/wechat" + q;
  function count() {{
    var u = "/go/wechat" + (q ? q + "&" : "?") + "a=copy";
    try {{ if (navigator.sendBeacon && navigator.sendBeacon(u)) return; }} catch (e) {{}}
    try {{ fetch(u, {{ method: "POST", keepalive: true }}); }} catch (e) {{}}
  }}
  function fallback() {{
    var t = document.createElement("textarea");
    t.value = id; t.setAttribute("readonly", ""); t.style.position = "absolute"; t.style.left = "-9999px";
    document.body.appendChild(t); t.select(); t.setSelectionRange(0, id.length);
    var ok = false; try {{ ok = document.execCommand("copy"); }} catch (e) {{}}
    document.body.removeChild(t); return ok;
  }}
  document.getElementById("copy").addEventListener("click", function () {{
    var show = function (ok) {{ done.textContent = ok ? "已复制：" + id : "请长按上方的微信号复制"; }};
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(id).then(function () {{ show(true); }}, function () {{ show(fallback()); }});
    }} else {{ show(fallback()); }}
    count();
  }});
}})();
</script>
</body>
</html>
"""


def main() -> None:
    out = ROOT / "zh-hans" / "agent" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(), encoding="utf-8")
    print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
