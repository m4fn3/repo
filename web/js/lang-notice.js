// Small "this page is also available in ..." notice. No automatic redirect, no cookie:
// it only reads this page's own <link rel="alternate" hreflang> tags (so it can only point to pages
// that exist) and the browser's preferred language. Closing it is remembered in localStorage.
(function () {
    var KEY = 'mafu-lang-notice-closed';
    try { if (localStorage.getItem(KEY)) return; } catch (e) {}
    // not for people moving around inside the site (including someone who just switched language), as on Otteric's LP
    try { if (document.referrer && new URL(document.referrer).host === location.host) return; } catch (e) {}
    var page = (document.documentElement.lang || 'en');
    var alts = {};
    document.querySelectorAll('link[rel="alternate"][hreflang]').forEach(function (l) {
        if (l.hreflang !== 'x-default') alts[l.hreflang] = l.href;
    });
    function toSite(tag) {
        tag = (tag || '').toLowerCase();
        if (tag.indexOf('ja') === 0) return 'ja';
        if (tag.indexOf('zh') === 0) {
            return /^zh-(hant|tw|hk|mo)/.test(tag) ? 'zh-Hant' : 'zh-Hans';
        }
        if (tag.indexOf('en') === 0) return 'en';
        return null;
    }
    var prefs = navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language];
    var want = null;
    for (var i = 0; i < prefs.length && !want; i++) want = toSite(prefs[i]);
    if (!want || want === page || !alts[want]) return;
    var TEXT = {
        'en': ['This page is also available in English.', 'Open', 'Close'],
        'ja': ['このページは日本語でも読めます。', '開く', '閉じる'],
        'zh-Hans': ['本页面有简体中文版本。', '打开', '关闭'],
        'zh-Hant': ['本頁面有繁體中文版本。', '開啟', '關閉']
    }[want];
    var bar = document.createElement('div');
    bar.className = 'lang_notice';
    bar.lang = want;
    var p = document.createElement('span');
    p.textContent = TEXT[0] + ' ';
    var a = document.createElement('a');
    a.href = alts[want];
    a.hreflang = want;
    a.textContent = TEXT[1];
    var x = document.createElement('button');
    x.type = 'button';
    x.setAttribute('aria-label', TEXT[2]);
    x.textContent = '×';
    x.onclick = function () {
        bar.remove();
        try { localStorage.setItem(KEY, '1'); } catch (e) {}
    };
    p.appendChild(a);
    bar.appendChild(p);
    bar.appendChild(x);
    // under the site header, like Otteric's LP (falls back to the top of the page)
    var head = document.querySelector('header.site_head');
    if (head && head.parentNode) head.parentNode.insertBefore(bar, head.nextSibling);
    else document.body.insertBefore(bar, document.body.firstChild);
})();
