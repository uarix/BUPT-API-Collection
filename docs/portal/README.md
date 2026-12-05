# 信息服务门户 API

北京邮电大学信息服务门户（`my.bupt.edu.cn`）的接口整理。
校内通知、校内新闻、学术讲座、公示公告、办事指南等栏目都在这个站点下。

- **站点**：<http://my.bupt.edu.cn>
- **性质**：服务端渲染的 JSP 站点（`VWebServer/6.0.0` + Visual SiteBuilder 9），
  **没有 JSON 列表接口**，列表和正文都是 HTML，需要解析
- **范围**：只读的通知浏览类接口；不包含会修改数据的打点/点击接口
- **鉴权**：**全站需要登录**，登录态是站点自己的 `JSESSIONID` Cookie

## ⚠️ 使用声明

- 仅供学习和技术研究，严禁用于非法用途
- 请遵守学校网络使用准则
- 上游请求间隔建议 **≥ 1 秒**（本目录参考实现默认 1.5 秒），禁止高并发抓取
- 不要把 `JSESSIONID` 提交到代码仓库或分享给他人：**它等同于你的登录凭证**
- 站点随时可能改模板，本文档描述的结构以 2026-12 为准

## 接口索引

| 接口 | 方法 | 用途 | 鉴权 | 返回 | 文档 |
| --- | --- | --- | --- | --- | --- |
| `/list.jsp` | GET | 标准列表（通知/新闻/公告） | 需登录 | HTML | [list-and-content.md](list-and-content.md#标准列表) |
| `/jz_list.jsp` | GET | 学术讲座列表 | 需登录 | HTML | [list-and-content.md](list-and-content.md#讲座列表) |
| `/xntz_content.jsp` 等 | GET | 正文 | 需登录 | HTML | [list-and-content.md](list-and-content.md#正文) |
| `/system/resource/code/news/click/batchclicktimes.jsp` | GET | 批量阅读量 | 需登录 | JSON | [clicks-and-dwr.md](clicks-and-dwr.md#阅读量接口) |
| `/system/resource/code/news/click/clicktimes.jsp` | GET | 单条阅读量 | 需登录 | JSON | [clicks-and-dwr.md](clicks-and-dwr.md#阅读量接口) |
| `/system/resource/code/news/click/dynclicksbatch.jsp` | GET | 批量阅读量（纯文本） | 需登录 | 文本 | [clicks-and-dwr.md](clicks-and-dwr.md#阅读量接口) |
| `/system/resource/code/news/click/dynclicks.jsp` | GET | 单条阅读量（纯文本） | 需登录 | 文本 | [clicks-and-dwr.md](clicks-and-dwr.md#阅读量接口) |
| `/system/_content/download.jsp` | GET | 附件下载 | 需登录 | 文件 | [list-and-content.md](list-and-content.md#附件) |
| `/system/dwr/call/plaincall/NewsSearchDWR.*.dwr` | POST | 搜索频率校验（DWR） | 需登录 | JS 文本 | [clicks-and-dwr.md](clicks-and-dwr.md#dwr-频率校验) |
| `/system/resource/code/news/newsearch/createimage.jsp` | GET | 搜索验证码图 | 需登录 | JPEG | [clicks-and-dwr.md](clicks-and-dwr.md#验证码) |
| `/fz_ssjg.jsp` | POST/GET | 站点搜索（**当前故障**） | 需登录 | HTML | [clicks-and-dwr.md](clicks-and-dwr.md#站点搜索当前是坏的) |

## 通用约定

- **Base URL**：`http://my.bupt.edu.cn`
- **端口**：只有 **80**。`443` 连不上（实测超时），所有请求走 `http`
- **字符编码**：UTF-8
- **会话**：登录后服务端下发 `JSESSIONID`（32 位十六进制），放在 `Cookie` 头里即可
- **返回格式**：除阅读量外全是 HTML。**不存在"列表 JSON 接口"**，别去找了
- **限速**：客户端进程内上游请求间隔至少 1 秒

## 认证

### 获取会话

两种方式，都只依赖统一认证：

1. **直接拿 Cookie**：浏览器登录 <http://my.bupt.edu.cn>，开发者工具 →
   Application → Cookies → `http://my.bupt.edu.cn` → `JSESSIONID` 复制值。
2. **用账号密码登录**：按下面的链路自己走一遍，服务端会下发 `JSESSIONID`。
   参考客户端实现了这条路（`--user` / `--password`）。

### 未登录时的两种表现（都要处理）

1. `302` 到 `https://auth.bupt.edu.cn/authserver/login?service=...`
2. 返回 `200`，但最终 URL 停在 `.../system/resource/code/auth/clogin.jsp?owner=1664271694`，
   页面只有约 **1.2 KB**（靠 JS 再跳转）

第二种最容易踩坑：**只看响应体会误判成"这一页没有内容"**。正确做法是同时检查
**最终 URL** 和页面结构（列表页必然包含 `newslist` 或 `totalpage`）。

### 完整登录链路

```
GET  /list.jsp?urltype=tree.TreeTempUrl&wbtreeid=1154
  → 302 /system/resource/code/auth/clogin.jsp?owner=1664271694
  → 302 https://auth.bupt.edu.cn/authserver/login?service=<clogin.jsp 的 URL>
POST CAS（username / password / execution / _eventId=submit）
  → 302 /system/resource/code/auth/clogin.jsp?owner=...&ticket=ST-...
       （clogin.jsp 在服务端用 ticket 调 serviceValidate 换身份）
  → 302 目标页 + Set-Cookie: JSESSIONID
```

和很多 SPA 站点不同，这里 ticket 是 **JSP 服务端兑换**的，回跳后立刻就有会话，
不需要前端 JS 参与。所以只要能拿到 `JSESSIONID`，后面的请求都不需要再碰 CAS。

### 实现这段登录会踩的坑（实测）

1. **TLS 配置取决于运行时，别想当然。** 2026-12 复测：Python 3.14 /
   OpenSSL 3.0 的**默认**上下文就能和 `auth.bupt.edu.cn` 握手（直接返回 200），
   不需要放宽。但在更严格的运行时上同一条链会挂——Node 的 OpenSSL 3 默认
   `SECLEVEL=2` 拒绝弱套件，Windows schannel 还会报 `SEC_E_NO_CREDENTIALS`。
   换语言实现时先单独测这一步，别把"网络错误"当成"密码错误"。
2. **密码错误时 CAS 返回 401 并停在登录页。** 判断成败要看 **HTTP 状态码**
   和 **最终 URL**，不能只看页面里有没有某些标记。
   这个站点的错误页里同样会带 JS 片段，靠"页面里有没有跳转脚本"判断会误判成登录成功。
3. **登录链要跨 `my.bupt.edu.cn` 和 `auth.bupt.edu.cn` 两个域。**
   Cookie 必须在整条重定向链上累积（尤其 `CASPRIVACY` / `CASTGC`），
   否则带 ticket 回跳那一步换不到身份。
4. **CAS 域也下发同名 `JSESSIONID`。** 判断"是否已登录门户"不能只看
   Cookie 名字，要结合**域**：`auth.bupt.edu.cn` 的 `JSESSIONID` 不是门户会话，
   拿它去请求 `my.bupt.edu.cn` 依然会被踢回登录页。
5. **`execution` 每次登录页都会变**，必须现取现用，不能缓存。

## 栏目

`wbtreeid` 是栏目编号，列表页用 `?wbtreeid=<ID>` 指定。对照表见
[columns.md](columns.md)（81+ 个，2026-12 快照）。

注意 `1154`（校内通知）是个**聚合栏目**：它把各部门发布的通知汇总在一起，
所以同一条记录的 `wbtreeid` 可能是 `1158`（党政办公室）、`2149`（教务部）等，
而不是 `1154`。详见 [list-and-content.md](list-and-content.md#易错点)。

## 参考实现

本目录文档对应的参考客户端见仓库根目录 `bupt_portal.py`
（Python 3.10+，仅标准库，只读；Cookie 或账号密码登录）：

```bash
# 方式一：浏览器里的 Cookie
export BUPT_COOKIE="JSESSIONID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
# 方式二：学号 + 密码（客户端自己走统一认证）
export BUPT_USER=2026xxxxxx BUPT_PWD="****"

python bupt_portal.py --columns            # 已知栏目
python bupt_portal.py -p 1                 # 校内通知第 1 页
python bupt_portal.py -p 1-3 --clicks      # 带阅读量
python bupt_portal.py -t 1300 -p 1         # 学术讲座
python bupt_portal.py --detail 137558      # 正文
python bupt_portal.py -p 1-5 --json out.json

# 也可以在命令行直接给账号
python bupt_portal.py -u 2026xxxxxx -P "****" -p 1
```

## 已知限制

- 站点自带的搜索（`fz_ssjg.jsp`）**当前是坏的**：只返回空壳页，没有"共 N 条"，
  浏览器里同样搜不出内容。要按关键词找内容只能自己翻页 + 本地过滤
- 列表标题可能被模板截断（讲座列表尤其明显，带 `...`），完整标题看正文页
- 讲座正文常常是海报图片，`text` 可能为空，内容在 `images` 里
- `datainput.jsp` / `addclicktimes.jsp` 会改浏览量，**不要调用**，参考实现里也没有
