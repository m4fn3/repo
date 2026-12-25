#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
B = "https://mafu.dev/web/depictions/images/b"
SHOT = "https://mafu.dev/web/depictions/images"
WEBIMG = "https://mafu.dev/web/images"
WECHAT_ID = "henan-0318"

SLUG = {"K2geIsland": "k2geisland", "Myrtle": "myrtle", "MikkyyPro": "mikkyy-pro", "K2gecamen": "k2gecamen"}
YEN = {"K2geIsland": 750, "Myrtle": 1000, "MikkyyPro": 800, "K2gecamen": 1000}
USD = {"K2geIsland": "4.99", "Myrtle": "5.99", "MikkyyPro": "4.99", "K2gecamen": "5.99"}
SHOTS = {
    "K2geIsland": [f"{SHOT}/K2geIsland_preview{n}.jpg" for n in (7, 2, 3, 4, 1)],
    "Myrtle": [f"{WEBIMG}/Myrtle_preview{n}.png" for n in (1, 3, 4, 2, 5)],
    "MikkyyPro": [f"{WEBIMG}/MikkyyPro_preview{n}.png" for n in (3, 6, 5, 4, 1, 2)],
    "K2gecamen": [f"{WEBIMG}/K2gecamen_preview{n}.png" for n in (1, 2)],
}


def label(text, size=16, weight="regular", align=1):
    return {"class": "DepictionLabelView", "text": text, "fontSize": size, "fontWeight": weight, "alignment": align}


def md(text, raw=False):
    v = {"class": "DepictionMarkdownView", "markdown": text}
    if raw:
        v["useRawFormat"] = True
    return v


def head(text):
    return md(f"<p style='text-align:center;font-size:20px;font-weight:700;line-height:1.3;margin:4px 0'>{text}</p>", raw=True)


def chips(items, tint):
    v = label(" · ".join(items), 16, "semibold")
    v["textColor"] = tint
    return v


def button(text, action):
    return {"class": "DepictionButtonView", "text": text, "action": action, "openExternal": True}


def row(title, action):
    return {"class": "DepictionTableButtonView", "title": title, "action": action, "openExternal": True}


def image(name, w, h):
    return {"class": "DepictionImageView", "URL": f"{B}/{name}", "width": w, "height": h, "cornerRadius": 10, "alignment": 1}


def spacer(n=8):
    return {"class": "DepictionSpacerView", "spacing": n}


def shots(urls, alt):
    return {"class": "DepictionScreenshotsView", "itemCornerRadius": 12, "itemSize": "{180, 355}",
            "screenshots": [{"url": u, "accessibilityText": alt} for u in urls]}


SEP = {"class": "DepictionSeparatorView"}

HERO = {
    "en": {"K2geIsland": [image("K2geIsland_hero.png", 290, 251)], "Myrtle": [image("Myrtle_hero.png", 340, 213)],
           "MikkyyPro": [image("MikkyyPro_hero.png", 340, 234)], "K2gecamen": []},
    "zh": {"K2geIsland": [image("K2geIsland_hero.png", 290, 251)], "Myrtle": [image("Myrtle_hero.png", 340, 213)],
           "MikkyyPro": [image("MikkyyPro_hero.png", 340, 234)], "K2gecamen": []},
}
FIMG = {
    "K2geIsland": [("K2geIsland_notify.png", 340, 104), ("K2geIsland_color.png", 340, 92), ("K2geIsland_opacity.png", 340, 92),
                   ("K2geIsland_position.png", 340, 89), None],
    "Myrtle": [None, ("Myrtle_window.png", 340, 196), None, None, None],
    "MikkyyPro": [("MikkyyPro_cc.png", 340, 239), None, None, None],
    "K2gecamen": [None, ("K2gecamen_gestures.png", 340, 136), None, None],
}

TEXT = {
 "en": {
  "features": "Features", "shots": "Screenshots", "again": "Get it now", "more": "More tweaks by mafu",
  "details": "Full details on the website", "help": "Activation help: X @m4fn3", "alt": "Screenshot",
  "others": {"K2geIsland": "K2geIsland: a colorful, transparent Dynamic Island", "Myrtle": "Myrtle: multitasking with simple gestures",
             "MikkyyPro": "Mikkyy Pro: a lightweight theme engine", "K2gecamen": "K2gecamen: capture moments anytime, anywhere"},
  "p": {
   "K2geIsland": dict(catch="A colorful, transparent Dynamic Island with beautiful notifications", support=["iOS 16–17", "Rootless", "Roothide"],
     f=[("1. Notifications in the island", "See the sender's picture and the message at a glance. Choose what tap, long press, and swipe down do."),
        ("2. Colors your way", "Fixed, dynamic, or random colors, set per app or per activity type."),
        ("3. Transparency and outline", "Adjust opacity, outline, and glow freely."),
        ("4. Position and size", "Move the island and change its width and height."),
        ("5. Works on notch iPhones", "Since 1.2.0 the native Dynamic Island turns on by itself. No DynamicCow needed.")]),
   "Myrtle": dict(catch="Multitasking with simple gestures", support=["iOS 15–26", "Rootless", "Roothide"],
     f=[("1. Swipe from the edge", "Open favorite apps, recent apps, an A to Z list, Shortcuts, URLs, and system actions."),
        ("2. Apps in a floating window", "Snap, pin, resize, rotate, and switch apps inside the window."),
        ("3. One window or many", "A light One-window mode by default, with Multi-window mode when you want it."),
        ("4. Open anything in a window", "Notifications, universal links, shared files, and AirDrop destinations."),
        ("5. Keyboard support", "Works with a hardware keyboard, plus a compact 16:9 layout.")]),
   "MikkyyPro": dict(catch="A lightweight theme engine. Your theme, everywhere.", support=["iOS 16–17", "Rootless", "Roothide"],
     f=[("1. Theme the whole system", "App icons, live Calendar and Clock icons, Settings, Control Center, the share sheet, and the status bar."),
        ("2. Use the themes you have", "Installed themes in common formats such as SnowBoard work as they are."),
        ("3. Fine-tune your icons", "Icon masks, corner radius, icon size, hidden labels, and no touch overlays."),
        ("4. Light and stable", "Built for iOS 16–17 and runs smoothly.")],
     extra=["Only need themed app icons? The free Mikkyy is enough."]),
   "K2gecamen": dict(catch="Capture moments anytime, anywhere, without opening the Camera app.", support=["iOS 14–26", "Rootful", "Rootless", "Roothide"],
     lines=["• Photos, video, and audio", "• Control Center or side buttons", "• Music and calls keep playing"],
     f=[("1. Capture in the background", "Keep using any app while you take photos, record video, or record audio."),
        ("2. Start it your way", "Pick a trigger for each action: Control Center, or volume and power button gestures."),
        ("3. Camera and quality", "Front, rear, 0.5x Ultra Wide, or 1x. Set the quality, frame rate, save location, and file name."),
        ("4. No accidental captures", "Haptic confirmation, and gestures can be turned off on the lock screen.")],
     extra=["*Use background capture only where permitted and obtain any required consent.*"]),
  }},
 "zh": {
  "features": "功能介绍", "shots": "截图", "again": "立即购买", "more": "mafu 的其他插件",
  "details": "详细介绍", "help": "激活问题：X @m4fn3", "qq": "更新公告 QQ 群：556484926", "alt": "截图",
  "others": {"K2geIsland": "K2geIsland：彩色、透明、通知，让灵动岛更好看", "Myrtle": "Myrtle：简单手势，轻松分屏、小窗",
             "MikkyyPro": "Mikkyy Pro：轻量主题引擎，让主题无处不在", "K2gecamen": "K2gecamen：不用打开相机，后台录像"},
  "p": {
   "K2geIsland": dict(catch="彩色、透明、通知——让灵动岛更好看", support=["iOS 16–17", "无根", "隐根"],
     f=[("1. 通知显示在灵动岛", "头像、消息内容一目了然，轻点、长按、下滑可自定义"),
        ("2. 五彩配色", "固定、动态、随机，还能按 App、按活动类型分别配色"),
        ("3. 透明与描边", "透明度、描边、发光自由调节"),
        ("4. 位置与大小", "上下左右的位置、宽度和高度随心调整"),
        ("5. 刘海屏也能用", "1.2.0 起自动开启原生灵动岛，无需 DynamicCow")]),
   "Myrtle": dict(catch="简单手势，轻松分屏、小窗", support=["iOS 15–26", "无根", "隐根"],
     f=[("1. 边缘手势，随时呼出", "常用 App、最近 App、按字母排序的列表，还有快捷指令、网址和系统操作"),
        ("2. 小窗打开 App", "吸附、固定、调整大小、旋转，在小窗里切换 App"),
        ("3. 单窗口和多窗口", "默认轻量的单窗口，需要时可开启多窗口"),
        ("4. 通知、链接、文件直接进小窗", "通知、通用链接、分享的文件、隔空投送都能在小窗打开"),
        ("5. 支持键盘", "外接键盘可用，还有 16:9 紧凑布局")]),
   "MikkyyPro": dict(catch="轻量主题引擎，让主题无处不在", support=["iOS 16–17", "无根", "隐根"],
     f=[("1. 整个系统都能美化", "App 图标、日历和时钟实时图标，还有设置、控制中心、分享菜单、状态栏"),
        ("2. 直接用你的主题", "已安装的 SnowBoard 等常见格式的主题，无需转换即可使用"),
        ("3. 图标随心调", "图标遮罩、圆角、大小，隐藏图标名称和按下的阴影"),
        ("4. 稳定、轻量", "专为 iOS 16–17 打造，流畅不卡顿")],
     extra=["只美化 App 图标的话，可以用免费版 Mikkyy。"]),
   "K2gecamen": dict(catch="不用打开相机，随时随地后台录像", support=["iOS 14–26", "有根", "无根", "隐根"],
     lines=["• 后台拍照、录像、录音", "• 控制中心、音量键或电源键一键开始", "• 录像时音乐、通话不中断"],
     f=[("1. 后台拍摄", "不用打开相机 App，其他 App 照常使用，照片、视频、录音都可以"),
        ("2. 想怎么开始都行", "拍照、录像、录音分别指定：控制中心，或音量键、电源键手势"),
        ("3. 镜头和画质", "前置、后置、0.5x 超广角、1x，画质、帧率、保存位置和文件名都能设置"),
        ("4. 防误触", "触感反馈确认，锁屏时可停用手势")],
     extra=["*请在法律允许的范围内使用，需要时请取得对方同意。*"]),
  }},
}


def buy_block(lang, key):
    slug = SLUG[key]
    card = f"https://mafu.dev/buy/{slug}?utm_source=depiction"
    if lang == "en":
        return [button(f"Buy for {YEN[key]} JPY (≈ ${USD[key]})", card)]
    agent = f"https://mafu.dev/zh-hans/agent/?p={slug}&src=depiction"
    wechat = md(f"<p style='text-align:center'>添加经销商微信 <span style='background:#FDE68A;color:#111'>&nbsp;<b>{WECHAT_ID}</b>&nbsp;</span>"
                "<br>支付宝 / 微信支付均可</p>", raw=True)
    return [button("支付宝 / 微信支付购买", agent), wechat, row(f"国际信用卡购买 · {YEN[key]}日元（约 {USD[key]} 美元）", card)]


def details(lang, key, tint):
    L, P = TEXT[lang], TEXT[lang]["p"][key]
    slug = SLUG[key]
    site = "https://mafu.dev/tweak" if lang == "en" else "https://mafu.dev/zh-hans/tweak"
    catch = head(P["catch"]) if lang == "en" else label(P["catch"], 20, "bold")
    views = [catch, chips(P["support"], tint)] + HERO[lang][key]
    if P.get("lines"):
        views += [label(x, 17, "semibold", 0) for x in P["lines"]] + [spacer(4)]
    buy = buy_block(lang, key)
    views += buy + [label(L["features"], 22, "bold", 0)]
    for (title, line), img in zip(P["f"], FIMG[key]):
        views += [label(title, 18, "bold", 0), md(line)] + ([image(*img)] if img else []) + [spacer(6)]
    views += [md(x) for x in P.get("extra", [])]
    views += [label(L["shots"], 18, "bold", 0), shots(SHOTS[key], L["alt"])]
    views += [SEP, label(L["again"], 18, "bold")] + buy
    views += [row(L["details"], f"{site}/{slug}/")]
    if L.get("qq"):
        views += [row(L["qq"], f"{site}/{slug}/")]
    views += [row(L["help"], "https://x.com/m4fn3"), SEP, label(L["more"], 17, "bold", 0)]
    views += [row(t, f"{site}/{SLUG[k]}/") for k, t in L["others"].items() if k != key]
    return views


def check_text(views):
    for v in views:
        for t in (v.get("text"), v.get("markdown"), v.get("title")):
            assert not t or "—" not in t or any("一" <= ch <= "鿿" for ch in t), f"em dash in English text: {t}"


def main():
    for key in SLUG:
        en_path = ROOT / "web" / "depictions" / f"{key}.json"
        doc = json.loads(en_path.read_text(encoding="utf-8"))
        tabs = doc["tabs"]
        assert tabs[0].get("tabname") == "Details" and tabs[1].get("tabname") == "Changelog", key
        en_views = details("en", key, doc["tintColor"])
        check_text(en_views)
        tabs[0] = {"class": "DepictionStackView", "tabname": "Details", "views": en_views}
        en_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        zh = dict(doc)
        zh["tabs"] = [{"class": "DepictionStackView", "tabname": "详情", "views": details("zh", key, doc["tintColor"])},
                      dict(tabs[1], tabname="更新日志")] + tabs[2:]
        zh_path = ROOT / "l10n" / "zh-Hans" / "depictions" / f"{key}.json"
        zh_path.parent.mkdir(parents=True, exist_ok=True)
        zh_path.write_text(json.dumps(zh, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("wrote", en_path.relative_to(ROOT), "and", zh_path.relative_to(ROOT))


if __name__ == "__main__":
    main()
