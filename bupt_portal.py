#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""my.bupt.edu.cn 信息服务门户的只读参考客户端（Python 3.10+，仅标准库）。

配套文档见 docs/portal/。设计取向：

  * 只读 —— 不调用任何会改数据的接口（addclicktimes.jsp / datainput.jsp 一律不碰）。
  * 两种登录方式 —— 可以直接填浏览器里的 JSESSIONID，也可以给学号密码，
    由客户端走统一认证自己换会话；两者都支持时 Cookie 优先。
  * 慢 —— 默认请求间隔 1.5 秒，站点有频率限制，别写高并发。

用法：

    export BUPT_COOKIE="JSESSIONID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
    # 或者
    export BUPT_USER=2026xxxxxx BUPT_PWD=****

    python bupt_portal.py --columns                 # 已知栏目
    python bupt_portal.py -p 1                      # 校内通知第 1 页
    python bupt_portal.py -p 1-3 --clicks           # 带阅读量
    python bupt_portal.py -t 1300 -p 1              # 学术讲座
    python bupt_portal.py --detail 137558           # 正文
    python bupt_portal.py -p 1-5 --json out.json    # 存 JSON

作为库使用：

    from bupt_portal import Portal

    with Portal.from_cookie("JSESSIONID=xxxx", tree=1154) as portal:
        for row in portal.pages("1-3"):
            print(row["date"], row["title"])
        print(portal.detail(137558)["text"][:200])

    # 或者用账号密码
    with Portal.from_credentials("2026xxxxxx", "****", tree=1154) as portal:
        print(len(portal.pages("1")))
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

__version__ = "1.1.0"

BASE = "http://my.bupt.edu.cn"
OWNER = "1664271694"                      # 站点在点击量等接口里用的固定 owner
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
DEFAULT_DELAY = 1.5

LIST_URL = BASE + "/list.jsp"
JZ_LIST_URL = BASE + "/jz_list.jsp"
CLICKS_URL = BASE + "/system/resource/code/news/click/batchclicktimes.jsp"

#: 栏目 -> 列表模板 / 正文模板 / 每页条数。完整栏目表见 docs/portal/columns.md
COLUMNS = {
    1154: dict(name="校内通知", list="list.jsp", detail="xntz_content.jsp", per_page=20),
    1221: dict(name="校内新闻", list="list.jsp", detail="xnxw_content.jsp", per_page=20),
    1300: dict(name="学术讲座", list="jz_list.jsp", detail="hy_content.jsp", per_page=10),
}
DEFAULT_TREE = 1154


class PortalError(RuntimeError):
    """请求失败或登录态失效。"""


# ------------------------------------------------------------------ 小工具

def _ssl_context():
    """给统一认证用的宽松 TLS 上下文。

    2026-12 实测：Python 3.14 / OpenSSL 3.0 的**默认**配置就能和
    auth.bupt.edu.cn 握手（默认上下文直接返回 200），所以下面这些放宽
    在当前环境并不是必需的。

    仍然放宽最低版本和套件，是因为同一条登录链在更严格的运行时上会挂
    （Node 的 OpenSSL 3 默认 SECLEVEL=2 会拒绝弱套件，Windows schannel
    还会报 SEC_E_NO_CREDENTIALS）。保留这段是为了换语言/换环境时不用重踩。
    门户本身只有 80 端口，用不到它；只有被 302 到 CAS 时才走到。
    """
    import warnings

    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        try:
            context.minimum_version = ssl.TLSVersion.TLSv1
        except (AttributeError, ValueError):
            pass
        try:
            context.set_ciphers("DEFAULT@SECLEVEL=1")
        except ssl.SSLError:
            pass
    return context


def _clean(text):
    from html import unescape

    if not text:
        return ""
    return unescape(re.sub(r"<[^>]+>", "", text)).strip()


def _absolute(href):
    href = (href or "").strip()
    if not href:
        return ""
    if href.startswith(("http://", "https://")):
        return href
    return BASE + "/" + href.lstrip("/")


def _split_qs(href):
    return dict(re.findall(r"[?&]([^=&]+)=([^&]*)", href or ""))


def _normalise_cookie(cookie):
    """接受 'JSESSIONID=xxx'、'JSESSIONID=xxx; foo=bar' 和裸的 xxx。"""
    text = (cookie or "").strip()
    if not text:
        raise PortalError("缺少 Cookie：用 --cookie 或环境变量 BUPT_COOKIE")
    if "=" not in text:
        text = "JSESSIONID=" + text
    return text


def _fill_jar(jar, cookie, host):
    """把 'a=1; b=2' 这样的串灌进 cookie jar，作用域限定在门户主机。"""
    for part in cookie.split(";"):
        if "=" not in part:
            continue
        name, value = part.split("=", 1)
        name, value = name.strip(), value.strip()
        if not name:
            continue
        jar.set_cookie(http.cookiejar.Cookie(
            version=0, name=name, value=value, port=None, port_specified=False,
            domain=host, domain_specified=False, domain_initial_dot=False,
            path="/", path_specified=True, secure=False, expires=None,
            discard=True, comment=None, comment_url=None, rest={}, rfc2109=False))


# ------------------------------------------------------------------ 会话

class Portal:
    """一个栏目（tree）的只读查询门面。"""

    def __init__(self, cookie="", tree=DEFAULT_TREE, timeout=20.0, delay=DEFAULT_DELAY,
                 user="", password=""):
        self.tree = int(tree)
        self.delay = float(delay)
        self.column = COLUMNS.get(self.tree, dict(
            name="栏目%s" % self.tree, list="list.jsp",
            detail="xntz_content.jsp", per_page=20))
        self.timeout = float(timeout)
        self.user = (user or "").strip()
        self.password = password or ""
        self._host = (urllib.parse.urlparse(BASE).hostname
                      or "my.bupt.edu.cn").lower()

        self._jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=_ssl_context()),
            urllib.request.HTTPCookieProcessor(self._jar))
        if cookie:
            _fill_jar(self._jar, _normalise_cookie(cookie), self._host)

    @classmethod
    def from_cookie(cls, cookie, tree=DEFAULT_TREE, **kwargs):
        return cls(cookie, tree, **kwargs)

    @classmethod
    def from_credentials(cls, user, password, tree=DEFAULT_TREE, **kwargs):
        """用统一认证账号登录，首次请求时自动完成。"""
        return cls("", tree, user=user, password=password, **kwargs)

    @property
    def name(self):
        return self.column["name"]

    def _has_session_cookie(self):
        """门户的 JSESSIONID 是否已在 jar 里。

        必须按主机匹配：CAS（auth.bupt.edu.cn）自己的会话 Cookie 也叫
        JSESSIONID，只看名字会把"还没登录"误判成"已登录"。
        """
        for item in self._jar:
            if item.name.upper() != "JSESSIONID":
                continue
            domain = (item.domain or "").lstrip(".").lower()
            # 空域 = 没限制；否则按 cookie 的域规则双向匹配（host 是域的子域、
            # 或者域是 host 的子域，都算这个 cookie 能带上）。
            if (domain == "" or domain == self._host
                    or self._host.endswith("." + domain)
                    or domain.endswith("." + self._host)):
                return True
        return False

    def ensure_session(self):
        """没有会话时用账号密码登录一次。"""
        if self._has_session_cookie():
            return
        if not (self.user and self.password):
            raise PortalError("缺少登录信息：需要 cookie，或学号 + 密码")
        self.login()

    def login(self):
        """走统一认证拿门户会话。

        链路：/list.jsp -> clogin.jsp -> CAS 登录页 -> POST 账号密码
              -> 带 ticket 回跳 clogin.jsp（服务端换票）-> 目标页 + JSESSIONID
        登录表单被拒时 CAS 返回 401 并停在登录页，据此判断成败。
        """
        if self._has_session_cookie():
            return
        probe = urllib.request.Request(
            LIST_URL + "?urltype=tree.TreeTempUrl&wbtreeid=%d" % self.tree,
            headers={"User-Agent": UA, "Accept": "text/html"})
        with self._opener.open(probe, timeout=self.timeout) as response:
            page = response.read().decode("utf-8", "replace")
            login_url = response.geturl()

        if "authserver/login" not in login_url:
            # 没被踢到 CAS，说明统一认证那边认为我们已登录；但门户会话还是要在。
            if not self._has_session_cookie():
                raise PortalError(
                    "统一认证已登录，但没有拿到门户会话（换票可能失败），"
                    "请重试或改用 --cookie")
            return

        execution = re.search(r'name="execution"\s+value="([^"]+)"', page)
        if execution is None:
            raise PortalError("没拿到统一认证登录页（execution 缺失）")

        form = urllib.parse.urlencode({
            "username": self.user,
            "password": self.password,
            "execution": execution.group(1),
            "_eventId": "submit",
            "submit": "登录",
        }).encode("utf-8")
        post = urllib.request.Request(login_url, data=form, headers={
            "User-Agent": UA,
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": login_url,
            "Accept": "text/html",
        })
        try:
            with self._opener.open(post, timeout=self.timeout) as response:
                body = response.read().decode("utf-8", "replace")
                final_url = response.geturl()
                status = getattr(response, "status", 200)
        except urllib.error.HTTPError as exc:
            status = exc.code
            body = exc.read().decode("utf-8", "replace")
            final_url = getattr(exc, "url", login_url) or ""

        if status == 401 or "authserver/login" in final_url:
            tip = re.search(r'id="showErrorTip"[^>]*>([\s\S]{0,300}?)<', body)
            detail = _clean(tip.group(1)) if tip else ""
            raise PortalError("学号或密码错误" + ("（%s）" % detail if detail else ""))

        if not self._has_session_cookie():
            raise PortalError("登录流程结束但没有拿到门户会话，站点可能改版了")

    # -------------------------------------------------------------- HTTP

    def get(self, url, params=None):
        """GET 一页，返回解码后的 HTML；不碰任何写接口。"""
        self.ensure_session()
        if params:
            sep = "&" if "?" in url else "?"
            url = url + sep + urllib.parse.urlencode(
                {k: v for k, v in params.items() if v not in (None, "")})
        request = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": BASE + "/list.jsp?urltype=tree.TreeTempUrl&wbtreeid=%d" % self.tree,
        })
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                charset = response.headers.get_content_charset() or "utf-8"
                text = response.read().decode(charset, "replace")
                final_url = response.geturl()
        except urllib.error.HTTPError as exc:
            raise PortalError("HTTP %s：%s" % (exc.code, url)) from exc
        except (urllib.error.URLError, TimeoutError, ssl.SSLError) as exc:
            raise PortalError("请求失败：%s（%s）" % (url, exc)) from exc

        # 未登录有两种表现，都要认：
        #   1) 直接 302 到 https://auth.bupt.edu.cn/authserver/login
        #   2) 返回 200，但最终 URL 停在 clogin.jsp（页面只有 1.2 KB，靠 JS 再跳转）
        if ("clogin.jsp" in final_url or "authserver/login" in final_url
                or "casLoginForm" in text):
            raise PortalError("登录态失效或未登录，请重新获取 JSESSIONID")
        return text

    # -------------------------------------------------------------- 列表

    def raw_page(self, page=None, total=None):
        """取一页列表 HTML。page 为 1 或缺省时不带分页参数。"""
        params = {"urltype": "tree.TreeTempUrl", "wbtreeid": self.tree}
        if page and page > 1:
            params.update({"totalpage": total, "PAGENUM": page})
        url = BASE + "/" + self.column["list"]
        html = self.get(url, params)
        # 结构兜底：登录失效时有过「200 + 空壳页」的情况，别把它当成 0 条
        if "newslist" not in html and "totalpage" not in html:
            raise PortalError(
                "返回的不是列表页（%d 字节），可能是登录态失效或栏目 ID 无效" % len(html))
        return html

    def parse_page(self, html):
        """解析一页列表。jz_list.jsp 与 list.jsp 结构不同，分开处理。"""
        if self.column["list"] == "jz_list.jsp":
            return self._parse_jz(html)
        return self._parse_news(html)

    def _parse_news(self, html):
        match = re.search(r'<ul class="newslist[^"]*">(.*?)</ul>', html or "", re.S)
        block = match.group(1) if match else (html or "")
        pattern = re.compile(
            r'<a\s+href="(?P<href>[^"]+)"[^>]*?\btitle="(?P<title>.*?)"[^>]*>'
            r'(?P<text>.*?)</a>\s*'
            r'(?:<span class="author">(?P<author>.*?)</span>)?\s*'
            r'(?:<span class="time">(?P<date>[\d\-]+)</span>)?', re.S)
        rows = []
        for item in pattern.finditer(block):
            href = item.group("href")
            query = _split_qs(href)
            rows.append({
                "title": _clean(item.group("title")) or _clean(item.group("text")),
                "author": _clean(item.group("author")),
                "date": (item.group("date") or "").strip(),
                "wbnewsid": query.get("wbnewsid", ""),
                "subtreeid": query.get("wbtreeid", ""),
                "url": _absolute(href),
            })
        return rows

    def _parse_jz(self, html):
        pattern = re.compile(
            r'<li>\s*<a href="(?P<href>[^"]+)"[^>]*>\s*(?P<title>.*?)\s*</a>\s*'
            r'<span>(?P<date>[^<]*)</span>', re.S)
        rows = []
        for item in pattern.finditer(html or ""):
            href = item.group("href")
            query = _split_qs(href)
            rows.append({
                "title": _clean(item.group("title")),
                "author": "",
                "date": item.group("date").strip(),
                "wbnewsid": query.get("wbnewsid", ""),
                "subtreeid": query.get("wbtreeid", ""),
                "url": _absolute(href),
            })
        return rows

    def total_pages(self, html):
        match = re.search(r"totalpage=(\d+)", html or "")
        return int(match.group(1)) if match else 1

    def iter_pages(self, pages="1", with_clicks=False):
        """逐页产出 (页码, 条目列表)。pages 支持 '1' / '2-5' / 'all'。"""
        html = self.raw_page()
        total = self.total_pages(html)
        wanted = _page_range(pages, total)
        if len(wanted) > 50:
            print("注意：本次要翻 %d 页，按 %.1f 秒间隔约需 %.0f 分钟，"
                  "站点有频率限制，建议分段抓。" % (len(wanted), self.delay,
                                                   len(wanted) * self.delay / 60),
                  file=sys.stderr)
        for page in wanted:
            if page == 1:
                rows = self.parse_page(html)
            else:
                time.sleep(self.delay)
                rows = self.parse_page(self.raw_page(page, total))
            if with_clicks and rows:
                time.sleep(self.delay)
                counts = self.clicks([row["wbnewsid"] for row in rows if row["wbnewsid"]])
                for row in rows:
                    row["clicks"] = counts.get(str(row["wbnewsid"]))
            yield page, rows

    def pages(self, pages="1", with_clicks=False):
        rows = []
        for _, part in self.iter_pages(pages, with_clicks):
            rows.extend(part)
        return rows

    # -------------------------------------------------------------- 正文

    def detail(self, ref):
        """抓一篇正文；ref 是 wbnewsid 或完整 URL。"""
        ref = str(ref).strip()
        if ref.startswith(("http://", "https://")):
            url = ref
        else:
            url = "%s/%s?urltype=news.NewsContentUrl&wbtreeid=%d&wbnewsid=%s" % (
                BASE, self.column["detail"], self.tree, ref)
        html = self.get(url)
        if "vsb_content" not in html and "singlemeta" not in html:
            raise PortalError("返回的不是正文页（%d 字节），可能是登录态失效" % len(html))
        return _parse_detail(html, url)

    # -------------------------------------------------------------- 阅读量

    def clicks(self, ids):
        """批量查阅读量，返回 {wbnewsid(str): 次数}。"""
        wanted = [str(i) for i in ids if str(i).strip()]
        if not wanted:
            return {}
        counts = {}
        for start in range(0, len(wanted), 40):
            chunk = wanted[start:start + 40]
            try:
                text = self.get(CLICKS_URL, {
                    "wbnewsid": ",".join(chunk), "owner": OWNER,
                    "type": "wbnews", "randomid": "n"})
                for row in json.loads(text):
                    counts[str(row["wbnewsid"])] = row.get("clicktime")
            except (PortalError, ValueError):
                continue
        return counts

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()
        return False

    def __repr__(self):
        return "<Portal tree=%s name=%s>" % (self.tree, self.name)


def _page_range(spec, total):
    text = str(spec).strip().lower()
    total = max(int(total or 1), 1)
    if text in ("all", "*", ""):
        return list(range(1, total + 1))
    try:
        if "-" in text:
            low_text, _, high_text = text.partition("-")
            low = int(low_text) if low_text.strip() else 1
            high = int(high_text) if high_text.strip() else total
        else:
            low = high = int(text)
    except ValueError:
        raise PortalError("页码写法不对：%r（应为 1 / 2-5 / all）" % spec) from None
    low, high = max(low, 1), min(high, total)
    return list(range(low, high + 1)) if high >= low else []


# ------------------------------------------------------------------ 正文解析

class _ContentParser(HTMLParser):
    """只取 #vsb_content 里的文字和图片。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._inside = False
        self._depth = 0
        self._skip = 0
        self.parts = []
        self.images = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if not self._inside:
            if tag == "div" and (attrs.get("id") or "").startswith("vsb_content"):
                self._inside = True
                self._depth = 1
            return
        if tag in ("script", "style"):
            self._skip += 1
        elif tag == "div":
            self._depth += 1
        elif tag == "img":
            src = attrs.get("orisrc") or attrs.get("src")
            if src:
                self.images.append(src)
        elif tag in ("p", "br", "tr", "li", "h1", "h2", "h3"):
            self.parts.append(chr(10))

    def handle_endtag(self, tag):
        if not self._inside:
            return
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        elif tag == "div":
            self._depth -= 1
            if self._depth <= 0:
                self._inside = False

    def handle_data(self, data):
        if self._inside and not self._skip:
            self.parts.append(data)


H1_RE = re.compile(r'<h1[^>]*class="[^"]*text-center[^"]*"[^>]*>(.*?)</h1>', re.S)
DEPT_RE = re.compile(r"发布(?:部门|单位)\s*[：:]\s*([^<\s]+)")
DATE_RE = re.compile(r"发布时间\s*[：:]\s*([\d\-]+)")
DOWNLOAD_RE = re.compile(r'<a[^>]+href="([^"]*download\.jsp[^"]*)"[^>]*>(.*?)</a>', re.S | re.I)


def _parse_detail(html, url=""):
    parser = _ContentParser()
    parser.feed(html or "")
    parser.close()

    text = "".join(parser.parts)
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r"\n\s*\n+", chr(10) + chr(10), text).strip()

    images = []
    for src in parser.images:
        link = _absolute(src)
        if link and link not in images:
            images.append(link)

    attachments = []
    seen = set()
    for match in DOWNLOAD_RE.finditer(html or ""):
        link = _absolute(match.group(1))
        if link in seen:
            continue
        seen.add(link)
        name = _clean(match.group(2)) or link.rsplit("/", 1)[-1]
        attachments.append({"name": name, "url": link})

    title = H1_RE.search(html or "")
    dept = DEPT_RE.search(html or "")
    when = DATE_RE.search(html or "")
    return {
        "title": _clean(title.group(1)) if title else "",
        "dept": dept.group(1) if dept else "",
        "date": when.group(1) if when else "",
        "text": text,
        "images": images,
        "attachments": attachments,
        "url": url,
    }


# ------------------------------------------------------------------ 命令行

def build_parser():
    parser = argparse.ArgumentParser(
        prog="bupt_portal",
        description="my.bupt.edu.cn 信息服务门户只读客户端（Cookie 或统一认证账号）")
    parser.add_argument("-c", "--cookie", default=os.environ.get("BUPT_COOKIE", ""),
                        help="JSESSIONID 或完整 Cookie 头；也可用环境变量 BUPT_COOKIE")
    parser.add_argument("-u", "--user", default=os.environ.get("BUPT_USER", ""),
                        help="学号，走统一认证登录；也可用环境变量 BUPT_USER")
    parser.add_argument("-P", "--password", default=os.environ.get("BUPT_PWD", ""),
                        help="密码；也可用环境变量 BUPT_PWD")
    parser.add_argument("-t", "--tree", type=int, default=DEFAULT_TREE,
                        help="栏目 ID，默认 1154（校内通知）")
    parser.add_argument("-p", "--pages", default="1", help="页码：1 / 2-5 / all")
    parser.add_argument("--detail", default="", help="抓单篇正文：wbnewsid 或完整 URL")
    parser.add_argument("--clicks", action="store_true", help="附带阅读量")
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY,
                        help="请求间隔秒数，默认 %.1f" % DEFAULT_DELAY)
    parser.add_argument("--json", dest="json_path", default="", help="结果写入 JSON 文件")
    parser.add_argument("--columns", action="store_true", help="列出已知栏目")
    parser.add_argument("--version", action="version", version="bupt_portal " + __version__)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.columns:
        for tree, column in sorted(COLUMNS.items()):
            print("%-5d %-8s list=%-12s detail=%-18s %d 条/页"
                  % (tree, column["name"], column["list"], column["detail"],
                     column["per_page"]))
        print("%-5d %s" % (0, "其他栏目用 -t <ID>，完整对照表见 docs/portal/columns.md"))
        return 0

    try:
        portal = Portal(args.cookie, args.tree, delay=args.delay,
                        user=args.user, password=args.password)
        if args.detail:
            document = portal.detail(args.detail)
            if args.json_path:
                if not _dump(document, args.json_path):
                    return 1
                print("已写入 %s" % args.json_path, file=sys.stderr)
            else:
                print(json.dumps(document, ensure_ascii=False, indent=2))
            return 0

        rows = portal.pages(args.pages, with_clicks=args.clicks)
        for row in rows:
            clicks = ""
            if args.clicks and row.get("clicks") is not None:
                clicks = "  [%s 次]" % row["clicks"]
            print("%s  %s %s%s" % (row["date"] or "-",
                                   (row["author"] or "-").ljust(14),
                                   row["title"], clicks))
            print("    " + row["url"])
        if args.json_path:
            if not _dump(rows, args.json_path):
                return 1
            print("已写入 %s（%d 条）" % (args.json_path, len(rows)), file=sys.stderr)
        return 0
    except PortalError as exc:
        print("错误：%s" % exc, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


def _dump(payload, path):
    """写 JSON 文件；失败只报一行，不甩 traceback。"""
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
    except OSError as exc:
        print("错误：写文件失败 %s（%s）" % (path, exc), file=sys.stderr)
        return False
    return True


if __name__ == "__main__":
    sys.exit(main())
